from fastapi import FastAPI, Depends, HTTPException, Request, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_, func
from database import get_db, create_tables, HotSearch, PromptTemplate, PromptGenerationLog
from scrapers import scrape_all_platforms
from classifier import HotSearchClassifier
from scheduler import start_scheduler, run_immediate_scrape, run_manual_scrape, get_scheduler_status, reload_scheduler_config
from ai_content_generator_v2 import ai_content_generator_v2
from topic_search import topic_searcher
from config.prompt_manager import prompt_manager
from config.collection_manager import collection_manager, CollectionMode
from services.prompt_service import PromptService, init_default_templates
from datetime import datetime, timedelta
from typing import List, Optional, Dict
import asyncio
import logging
import json
import os

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="热搜爬虫系统",
    description="多平台热搜数据抓取与展示系统",
    version="1.0.0"
)

# 创建数据库表
create_tables()

# 静态文件和模板配置
if not os.path.exists("static"):
    os.makedirs("static")
if not os.path.exists("templates"):
    os.makedirs("templates")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# 初始化分类器
classifier = HotSearchClassifier()

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request, db: Session = Depends(get_db)):
    """主页"""
    try:
        # 获取统计数据
        total_count = db.query(HotSearch).count()
        platforms = db.query(HotSearch.platform, func.count(HotSearch.id)).group_by(HotSearch.platform).all()
        categories = db.query(HotSearch.category, func.count(HotSearch.id)).group_by(HotSearch.category).all()
        
        stats = {
            "total": total_count,
            "platform_count": len(platforms),
            "category_count": len(categories),
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        # 获取热门关键词
        from collections import Counter
        import re
        
        # 获取所有关键词
        all_keywords = db.query(HotSearch.keywords).filter(HotSearch.keywords.isnot(None)).all()
        keyword_counter = Counter()
        
        for keyword_row in all_keywords:
            if keyword_row.keywords:
                # 分割关键词并统计
                keywords = [k.strip() for k in keyword_row.keywords.split(',') if k.strip() and len(k.strip()) > 1]
                keyword_counter.update(keywords)
        
        # 获取前20个热门关键词
        trending_keywords = [{"keyword": k, "count": v} for k, v in keyword_counter.most_common(20)]
        
        # 获取热搜榜单数据 (前50条)
        hot_searches = db.query(HotSearch).order_by(desc(HotSearch.created_at)).limit(50).all()
        
        # 转换为字典格式
        hot_searches_data = []
        for item in hot_searches:
            hot_searches_data.append({
                "id": item.id,
                "title": item.title,
                "platform": item.platform,
                "category": item.category,
                "heat_value": item.heat_value,
                "rank": item.rank,
                "description": item.description,
                "url": item.url or "",
                "ai_spoken_content": item.ai_spoken_content,
                "created_at": item.created_at.strftime("%Y-%m-%d %H:%M:%S") if item.created_at else ""
            })
        
    except Exception as e:
        logger.error(f"获取页面数据失败: {e}")
        stats = {
            "total": 0,
            "platform_count": 0,
            "category_count": 0,
            "last_updated": "获取失败"
        }
        trending_keywords = []
        hot_searches_data = []
    
    return templates.TemplateResponse("index.html", {
        "request": request, 
        "stats": stats,
        "trending_keywords": trending_keywords,
        "hot_searches": hot_searches_data
    })

@app.post("/api/scrape")
async def trigger_scrape(background_tasks: BackgroundTasks):
    """手动触发抓取"""
    try:
        background_tasks.add_task(run_immediate_scrape)
        return {"status": "success", "message": "抓取任务已启动"}
    except Exception as e:
        logger.error(f"触发抓取失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/hot_searches")
async def get_hot_searches(
    platform: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 50,
    hours: int = 24,
    db: Session = Depends(get_db)
):
    """获取热搜数据"""
    try:
        # 计算时间范围
        time_threshold = datetime.utcnow() - timedelta(hours=hours)
        
        # 构建查询
        query = db.query(HotSearch).filter(HotSearch.created_at >= time_threshold)
        
        if platform:
            query = query.filter(HotSearch.platform == platform)
        
        if category:
            query = query.filter(HotSearch.category == category)
        
        # 获取最新数据
        hot_searches = query.order_by(desc(HotSearch.created_at), HotSearch.rank).limit(limit).all()
        
        # 转换为字典格式
        result = []
        for hs in hot_searches:
            result.append({
                "id": hs.id,
                "platform": hs.platform,
                "title": hs.title,
                "rank": hs.rank,
                "heat_value": hs.heat_value,
                "category": hs.category,
                "keywords": hs.keywords,
                "url": hs.url,
                "description": hs.description,
                "ai_spoken_content": hs.ai_spoken_content,
                "content_generated_at": hs.content_generated_at.isoformat() if hs.content_generated_at else None,
                "content_generator": hs.content_generator,
                "created_at": hs.created_at.isoformat() if hs.created_at else None
            })
        
        return {"data": result, "count": len(result)}
        
    except Exception as e:
        logger.error(f"获取热搜数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats")
async def get_stats(hours: int = 24, db: Session = Depends(get_db)):
    """获取统计数据"""
    try:
        time_threshold = datetime.utcnow() - timedelta(hours=hours)
        
        # 平台统计
        platform_stats = db.query(
            HotSearch.platform,
            func.count(HotSearch.id).label('count')
        ).filter(
            HotSearch.created_at >= time_threshold
        ).group_by(HotSearch.platform).all()
        
        # 分类统计
        category_stats = db.query(
            HotSearch.category,
            func.count(HotSearch.id).label('count')
        ).filter(
            HotSearch.created_at >= time_threshold
        ).group_by(HotSearch.category).all()
        
        # 总数统计
        total_count = db.query(func.count(HotSearch.id)).filter(
            HotSearch.created_at >= time_threshold
        ).scalar()
        
        return {
            "total": total_count,
            "platforms": {stat.platform: stat.count for stat in platform_stats},
            "categories": {stat.category: stat.count for stat in category_stats},
            "last_updated": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"获取统计数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/trending")
async def get_trending_keywords(limit: int = 20, hours: int = 24, db: Session = Depends(get_db)):
    """获取热门关键词"""
    try:
        time_threshold = datetime.utcnow() - timedelta(hours=hours)
        
        hot_searches = db.query(HotSearch.keywords).filter(
            and_(
                HotSearch.created_at >= time_threshold,
                HotSearch.keywords.isnot(None),
                HotSearch.keywords != ''
            )
        ).all()
        
        # 统计关键词频次
        keyword_count = {}
        for hs in hot_searches:
            if hs.keywords:
                keywords = hs.keywords.split(',')
                for keyword in keywords:
                    keyword = keyword.strip()
                    if keyword and len(keyword) > 1:
                        keyword_count[keyword] = keyword_count.get(keyword, 0) + 1
        
        # 排序并返回前N个
        trending = sorted(keyword_count.items(), key=lambda x: x[1], reverse=True)[:limit]
        
        return {
            "keywords": [{"keyword": k, "count": c} for k, c in trending]
        }
        
    except Exception as e:
        logger.error(f"获取热门关键词失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/platforms")
async def get_platforms(db: Session = Depends(get_db)):
    """获取可用平台列表"""
    try:
        platforms = db.query(HotSearch.platform).distinct().all()
        return {
            "platforms": [{"value": p.platform, "label": get_platform_name(p.platform)} for p in platforms]
        }
    except Exception as e:
        logger.error(f"获取平台列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/categories")
async def get_categories(db: Session = Depends(get_db)):
    """获取可用分类列表"""
    try:
        categories = db.query(HotSearch.category).distinct().all()
        return {
            "categories": [c.category for c in categories if c.category]
        }
    except Exception as e:
        logger.error(f"获取分类列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/generate_content")
async def generate_ai_content(
    background_tasks: BackgroundTasks,
    platform: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 10,
    hours: int = 24,
    db: Session = Depends(get_db)
):
    """为热搜生成AI口述内容"""
    try:
        # 计算时间范围
        time_threshold = datetime.utcnow() - timedelta(hours=hours)
        
        # 构建查询 - 查找还没有生成AI内容的热搜
        query = db.query(HotSearch).filter(
            and_(
                HotSearch.created_at >= time_threshold,
                HotSearch.ai_spoken_content.is_(None)
            )
        )
        
        if platform:
            query = query.filter(HotSearch.platform == platform)
        
        if category:
            query = query.filter(HotSearch.category == category)
        
        # 获取需要生成内容的热搜
        hot_searches = query.order_by(desc(HotSearch.created_at)).limit(limit).all()
        
        if not hot_searches:
            return {"status": "success", "message": "没有需要生成内容的热搜", "count": 0}
        
        # 转换为字典格式
        hot_search_dicts = []
        for hs in hot_searches:
            hot_search_dicts.append({
                "id": hs.id,
                "platform": hs.platform,
                "title": hs.title,
                "category": hs.category,
                "heat_value": hs.heat_value,
                "description": hs.description
            })
        
        # 在后台任务中生成内容
        background_tasks.add_task(generate_and_save_content, hot_search_dicts, db)
        
        return {
            "status": "success", 
            "message": f"开始为 {len(hot_searches)} 个热搜生成AI内容",
            "count": len(hot_searches)
        }
        
    except Exception as e:
        logger.error(f"生成AI内容失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/spoken_content/{hot_search_id}")
async def get_spoken_content(hot_search_id: int, db: Session = Depends(get_db)):
    """获取单个热搜的AI口述内容"""
    try:
        hot_search = db.query(HotSearch).filter(HotSearch.id == hot_search_id).first()
        
        if not hot_search:
            raise HTTPException(status_code=404, detail="热搜不存在")
        
        # 如果没有AI内容，立即生成一个
        if not hot_search.ai_spoken_content:
            hot_search_dict = {
                "id": hot_search.id,
                "platform": hot_search.platform,
                "title": hot_search.title,
                "category": hot_search.category,
                "heat_value": hot_search.heat_value,
                "description": hot_search.description
            }
            
            # 生成AI内容
            content = await ai_content_generator_v2.generate_spoken_content(hot_search_dict)
            
            # 保存到数据库
            hot_search.ai_spoken_content = content
            hot_search.content_generated_at = datetime.utcnow()
            hot_search.content_generator = hot_search_dict.get('content_generator', 'fallback')
            db.commit()
        
        return {
            "id": hot_search.id,
            "title": hot_search.title,
            "platform": hot_search.platform,
            "category": hot_search.category,
            "ai_spoken_content": hot_search.ai_spoken_content,
            "content_generated_at": hot_search.content_generated_at.isoformat() if hot_search.content_generated_at else None,
            "content_generator": hot_search.content_generator
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取口述内容失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def generate_and_save_content(hot_search_dicts: List[dict], db_session):
    """生成并保存AI内容的后台任务"""
    try:
        # 生成AI内容
        processed_searches = await ai_content_generator_v2.batch_generate_content(hot_search_dicts)
        
        # 创建新的数据库会话用于后台任务
        from database import SessionLocal
        db = SessionLocal()
        
        try:
            # 保存生成的内容
            for processed_search in processed_searches:
                hot_search = db.query(HotSearch).filter(
                    HotSearch.id == processed_search['id']
                ).first()
                
                if hot_search:
                    hot_search.ai_spoken_content = processed_search.get('ai_spoken_content')
                    hot_search.content_generated_at = datetime.fromisoformat(
                        processed_search['content_generated_at']
                    ) if processed_search.get('content_generated_at') else datetime.utcnow()
                    hot_search.content_generator = processed_search.get('content_generator', 'fallback')
            
            db.commit()
            logger.info(f"成功保存 {len(processed_searches)} 个AI内容到数据库")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"后台生成AI内容失败: {e}")

@app.get("/api/ai_models/status")
async def get_ai_models_status():
    """获取AI模型状态"""
    try:
        from config.config_manager import config_manager
        
        model_status = config_manager.get_model_status()
        validation = config_manager.validate_config()
        
        return {
            "models": model_status,
            "validation": validation,
            "content_settings": config_manager.get_content_settings(),
            "template_settings": config_manager.get_template_settings()
        }
        
    except Exception as e:
        logger.error(f"获取AI模型状态失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/ai_models/{model_name}/toggle")
async def toggle_ai_model(model_name: str, enabled: bool = True):
    """启用/禁用AI模型"""
    try:
        from config.config_manager import config_manager
        
        success = config_manager.enable_model(model_name, enabled)
        
        if success:
            status = "启用" if enabled else "禁用"
            return {"status": "success", "message": f"模型 {model_name} {status}成功"}
        else:
            return {"status": "error", "message": f"模型 {model_name} 不存在"}
            
    except Exception as e:
        logger.error(f"切换模型状态失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/ai_models/{model_name}/api_key")
async def update_api_key(model_name: str, request: dict):
    """更新AI模型的API密钥"""
    try:
        from config.config_manager import config_manager
        
        api_key = request.get('api_key', '')
        success = config_manager.update_api_key(model_name, api_key)
        
        if success:
            return {"status": "success", "message": f"模型 {model_name} API密钥更新成功"}
        else:
            return {"status": "error", "message": f"更新API密钥失败"}
            
    except Exception as e:
        logger.error(f"更新API密钥失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== 提示词管理API接口 ==========

@app.get("/api/prompts")
async def get_prompt_templates():
    """获取所有提示词模板"""
    try:
        templates = prompt_manager.get_template_list()
        return {
            "status": "success",
            "templates": templates,
            "count": len(templates)
        }
    except Exception as e:
        logger.error(f"获取提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/prompts/{template_id}")
async def get_prompt_template(template_id: str):
    """获取指定提示词模板"""
    try:
        template = prompt_manager.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="模板不存在")
        
        return {
            "status": "success",
            "template": {
                "id": template_id,
                **template
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/prompts")
async def create_prompt_template(request: dict):
    """创建新的提示词模板"""
    try:
        template_id = request.get('id')
        template_data = request.get('template_data', {})
        
        if not template_id:
            raise HTTPException(status_code=400, detail="模板ID不能为空")
        
        # 验证模板数据
        is_valid, error_msg = prompt_manager.validate_template(template_data)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"模板验证失败: {error_msg}")
        
        # 检查模板是否已存在
        if prompt_manager.get_template(template_id):
            raise HTTPException(status_code=409, detail="模板ID已存在")
        
        success = prompt_manager.add_template(template_id, template_data)
        if not success:
            raise HTTPException(status_code=500, detail="创建模板失败")
        
        return {
            "status": "success",
            "message": f"模板 {template_id} 创建成功",
            "template_id": template_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/prompts/{template_id}")
async def update_prompt_template(template_id: str, request: dict):
    """更新提示词模板"""
    try:
        template_data = request.get('template_data', {})
        
        # 验证模板数据
        is_valid, error_msg = prompt_manager.validate_template(template_data)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"模板验证失败: {error_msg}")
        
        success = prompt_manager.update_template(template_id, template_data)
        if not success:
            raise HTTPException(status_code=404, detail="模板不存在或更新失败")
        
        return {
            "status": "success",
            "message": f"模板 {template_id} 更新成功"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/prompts/{template_id}")
async def delete_prompt_template(template_id: str):
    """删除提示词模板"""
    try:
        success = prompt_manager.delete_template(template_id)
        if not success:
            raise HTTPException(status_code=404, detail="模板不存在或不允许删除")
        
        return {
            "status": "success",
            "message": f"模板 {template_id} 删除成功"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/prompts/{template_id}/test")
async def test_prompt_template(template_id: str, request: dict):
    """测试提示词模板"""
    try:
        # 获取测试数据
        test_data = request.get('test_data', {})
        
        # 使用默认测试数据
        default_test_data = {
            'title': test_data.get('title', '测试热搜标题'),
            'category': test_data.get('category', '测试'),
            'heat_value': test_data.get('heat_value', '100万'),
            'description': test_data.get('description', '这是一个测试描述'),
            'keywords': test_data.get('keywords', '测试,关键词'),
            'platform': test_data.get('platform', 'test'),
            'platform_name': test_data.get('platform_name', '测试平台'),
            'url': test_data.get('url', 'https://test.com'),
            'min_length': test_data.get('min_length', 30),
            'max_length': test_data.get('max_length', 120),
            'current_time': datetime.now().strftime('%Y年%m月%d日'),
            'current_hour': datetime.now().hour
        }
        
        # 生成提示词
        prompt = prompt_manager.generate_prompt(template_id, default_test_data)
        if not prompt:
            raise HTTPException(status_code=404, detail="模板不存在或生成失败")
        
        return {
            "status": "success",
            "prompt": prompt,
            "test_data": default_test_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"测试提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/prompts/styles/settings")
async def get_style_settings():
    """获取风格设置"""
    try:
        styles = prompt_manager.get_style_settings()
        return {
            "status": "success",
            "styles": styles
        }
    except Exception as e:
        logger.error(f"获取风格设置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/prompts/export")
async def export_prompt_templates(request: dict):
    """导出提示词模板"""
    try:
        export_path = request.get('export_path', 'exported_prompts.json')
        
        # 确保导出路径安全
        if not export_path.endswith('.json'):
            export_path += '.json'
        
        # 使用临时文件夹
        import tempfile
        temp_dir = tempfile.mkdtemp()
        full_export_path = os.path.join(temp_dir, os.path.basename(export_path))
        
        success = prompt_manager.export_templates(full_export_path)
        if not success:
            raise HTTPException(status_code=500, detail="导出失败")
        
        # 读取导出内容
        with open(full_export_path, 'r', encoding='utf-8') as f:
            exported_data = json.load(f)
        
        return {
            "status": "success",
            "message": "导出成功",
            "data": exported_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"导出提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/prompts/import")
async def import_prompt_templates(request: dict):
    """导入提示词模板"""
    try:
        import_data = request.get('import_data', {})
        overwrite = request.get('overwrite', False)
        
        if not import_data:
            raise HTTPException(status_code=400, detail="导入数据不能为空")
        
        # 写入临时文件
        import tempfile
        temp_dir = tempfile.mkdtemp()
        temp_file = os.path.join(temp_dir, 'import_prompts.json')
        
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(import_data, f, ensure_ascii=False, indent=2)
        
        success = prompt_manager.import_templates(temp_file, overwrite)
        if not success:
            raise HTTPException(status_code=500, detail="导入失败")
        
        imported_count = len(import_data.get('prompt_templates', {}))
        
        return {
            "status": "success",
            "message": f"成功导入 {imported_count} 个模板",
            "count": imported_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"导入提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/generate_content_with_template")
async def generate_content_with_custom_template(
    background_tasks: BackgroundTasks,
    request: dict,
    db: Session = Depends(get_db)
):
    """使用指定模板生成AI内容"""
    try:
        hot_search_id = request.get('hot_search_id')
        template_id = request.get('template_id')
        
        if not hot_search_id:
            raise HTTPException(status_code=400, detail="热搜ID不能为空")
        
        if not template_id:
            raise HTTPException(status_code=400, detail="模板ID不能为空")
        
        # 获取热搜数据
        hot_search = db.query(HotSearch).filter(HotSearch.id == hot_search_id).first()
        if not hot_search:
            raise HTTPException(status_code=404, detail="热搜不存在")
        
        # 验证模板存在
        template = prompt_manager.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="模板不存在")
        
        # 转换为字典
        hot_search_dict = {
            "id": hot_search.id,
            "platform": hot_search.platform,
            "title": hot_search.title,
            "category": hot_search.category,
            "heat_value": hot_search.heat_value,
            "description": hot_search.description,
            "keywords": hot_search.keywords,
            "url": hot_search.url
        }
        
        # 生成内容
        content = await ai_content_generator_v2.generate_spoken_content(hot_search_dict, template_id)
        
        # 更新数据库
        hot_search.ai_spoken_content = content
        hot_search.content_generated_at = datetime.utcnow()
        hot_search.content_generator = f'template_{template_id}'
        db.commit()
        
        return {
            "status": "success",
            "message": f"使用模板 {template_id} 生成内容成功",
            "content": content,
            "template_used": template['name']
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"使用模板生成内容失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/search_topic")
async def search_topic(
    background_tasks: BackgroundTasks,
    request: dict,
    db: Session = Depends(get_db)
):
    """手动搜索热门话题"""
    try:
        keyword = request.get('keyword', '').strip()
        platforms = request.get('platforms', [])
        limit_per_platform = request.get('limit', 10)
        save_to_db = request.get('save_to_db', True)
        
        if not keyword:
            raise HTTPException(status_code=400, detail="关键词不能为空")
        
        logger.info(f"开始搜索话题: {keyword}")
        
        # 执行搜索
        search_results = await topic_searcher.search_all_platforms(
            keyword=keyword,
            platforms=platforms if platforms else None,
            limit_per_platform=limit_per_platform
        )
        
        # 统计搜索结果
        total_results = sum(len(results) for results in search_results.values())
        
        # 如果需要保存到数据库
        if save_to_db and total_results > 0:
            background_tasks.add_task(save_search_results_to_db, search_results)
        
        return {
            "status": "success",
            "keyword": keyword,
            "results": search_results,
            "total_count": total_results,
            "platforms": list(search_results.keys()),
            "message": f"成功搜索到 {total_results} 条相关内容"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"话题搜索失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/search_topic/suggestions/{keyword}")
async def get_topic_suggestions(keyword: str):
    """获取话题搜索建议"""
    try:
        suggestions = await topic_searcher.get_trending_related_topics(keyword)
        
        return {
            "keyword": keyword,
            "suggestions": suggestions,
            "count": len(suggestions)
        }
        
    except Exception as e:
        logger.error(f"获取话题建议失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def save_search_results_to_db(search_results: dict):
    """将搜索结果保存到数据库的后台任务"""
    try:
        from database import SessionLocal
        db = SessionLocal()
        
        try:
            for platform, results in search_results.items():
                for result in results:
                    # 检查是否已存在相同内容
                    existing = db.query(HotSearch).filter(
                        HotSearch.platform == result['platform'],
                        HotSearch.title == result['title']
                    ).first()
                    
                    if not existing:
                        hot_search = HotSearch(
                            platform=result['platform'],
                            title=result['title'],
                            rank=result['rank'],
                            heat_value=result['heat_value'],
                            category=result['category'],
                            keywords=result['keywords'],
                            url=result['url'],
                            description=result['description'],
                            created_at=result['created_at']
                        )
                        db.add(hot_search)
            
            db.commit()
            logger.info(f"成功保存搜索结果到数据库")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"保存搜索结果失败: {e}")

def get_platform_name(platform: str) -> str:
    """获取平台中文名"""
    names = {
        'weibo': '微博',
        'xiaohongshu': '小红书', 
        'zhihu': '知乎',
        'douyin': '抖音',
        'toutiao': '今日头条',
        'baidu': '百度',
        'netease': '网易新闻',
        'sina': '新浪新闻',
        'bilibili': '哔哩哔哩'
    }
    return names.get(platform, platform)

# === 采集管理API接口 ===

@app.get("/api/collection/status")
async def get_collection_status():
    """获取采集系统状态"""
    try:
        status = get_scheduler_status()
        return {
            "status": "success",
            "data": status
        }
    except Exception as e:
        logger.error(f"获取采集状态失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/collection/config")
async def get_collection_config():
    """获取采集配置"""
    try:
        config_data = {
            "collection_mode": collection_manager.get_collection_mode().value,
            "auto_collection": {
                "enabled": collection_manager.is_auto_collection_enabled(),
                "intervals": collection_manager.get_auto_collection_intervals(),
                "current_interval": collection_manager.get_current_interval()
            },
            "manual_collection": {
                "enabled": collection_manager.is_manual_collection_enabled()
            },
            "platforms": {
                platform: {
                    "enabled": config.enabled,
                    "priority": config.priority,
                    "max_items": config.max_items,
                    "retry_times": config.retry_times,
                    "rate_limit": config.rate_limit
                }
                for platform, config in collection_manager.platform_configs.items()
            },
            "content_generation": collection_manager.get_content_generation_config(),
            "data_management": {
                "auto_cleanup": collection_manager.is_auto_cleanup_enabled(),
                "retention_days": collection_manager.get_retention_days(),
                "cleanup_time": collection_manager.get_cleanup_time()
            },
            "monitoring": {
                "enabled": collection_manager.is_monitoring_enabled(),
                "alert_on_failure": collection_manager.should_alert_on_failure(),
                "success_rate_threshold": collection_manager.get_success_rate_threshold()
            }
        }
        
        return {
            "status": "success",
            "config": config_data
        }
    except Exception as e:
        logger.error(f"获取采集配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/collection/config")
async def update_collection_config(request: dict):
    """更新采集配置"""
    try:
        # 更新采集模式
        if "collection_mode" in request:
            mode_str = request["collection_mode"]
            try:
                mode = CollectionMode(mode_str)
                collection_manager.set_collection_mode(mode)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"无效的采集模式: {mode_str}")
        
        # 更新自动采集配置
        if "auto_collection" in request:
            auto_config = request["auto_collection"]
            if "enabled" in auto_config:
                collection_manager.config['auto_collection']['enabled'] = auto_config["enabled"]
            if "intervals" in auto_config:
                collection_manager.config['auto_collection']['intervals'].update(auto_config["intervals"])
        
        # 更新平台配置
        if "platforms" in request:
            platforms_config = request["platforms"]
            for platform, platform_data in platforms_config.items():
                if platform in collection_manager.platform_configs:
                    config = collection_manager.platform_configs[platform]
                    if "enabled" in platform_data:
                        config.enabled = platform_data["enabled"]
                    if "priority" in platform_data:
                        config.priority = platform_data["priority"]
                    if "max_items" in platform_data:
                        config.max_items = platform_data["max_items"]
                    if "retry_times" in platform_data:
                        config.retry_times = platform_data["retry_times"]
                    if "rate_limit" in platform_data:
                        config.rate_limit.update(platform_data["rate_limit"])
        
        # 更新内容生成配置
        if "content_generation" in request:
            collection_manager.config['content_generation'].update(request["content_generation"])
        
        # 更新数据管理配置
        if "data_management" in request:
            collection_manager.config['data_management'].update(request["data_management"])
        
        # 更新监控配置
        if "monitoring" in request:
            collection_manager.config['monitoring'].update(request["monitoring"])
        
        # 保存配置
        if not collection_manager.save_config():
            raise HTTPException(status_code=500, detail="保存配置失败")
        
        # 重新加载调度器配置
        reload_scheduler_config()
        
        return {
            "status": "success",
            "message": "配置更新成功"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新采集配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/collection/manual")
async def manual_collection(background_tasks: BackgroundTasks, request: dict = None):
    """手动触发采集"""
    try:
        platforms = None
        if request and "platforms" in request:
            platforms = request["platforms"]
        
        # 在后台执行手动采集
        background_tasks.add_task(run_manual_scrape, platforms)
        
        return {
            "status": "success",
            "message": "手动采集已启动",
            "platforms": platforms if platforms else collection_manager.get_enabled_platforms()
        }
    except Exception as e:
        logger.error(f"手动采集失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/collection/stats")
async def get_collection_stats():
    """获取采集统计信息"""
    try:
        stats = collection_manager.get_stats()
        return {
            "status": "success",
            "stats": stats
        }
    except Exception as e:
        logger.error(f"获取采集统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/collection/validate")
async def validate_collection_config(request: dict):
    """验证采集配置"""
    try:
        # 临时保存当前配置
        original_config = collection_manager.config.copy()
        original_platforms = collection_manager.platform_configs.copy()
        
        try:
            # 应用新配置
            if "config" in request:
                collection_manager.config.update(request["config"])
            if "platforms" in request:
                for platform, platform_data in request["platforms"].items():
                    if platform in collection_manager.platform_configs:
                        config = collection_manager.platform_configs[platform]
                        config.__dict__.update(platform_data)
            
            # 验证配置
            validation = collection_manager.validate_config()
            
            return {
                "status": "success",
                "validation": validation,
                "is_valid": len(validation["errors"]) == 0
            }
        finally:
            # 恢复原始配置
            collection_manager.config = original_config
            collection_manager.platform_configs = original_platforms
            
    except Exception as e:
        logger.error(f"验证采集配置失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ========== 提示词管理API ==========

@app.get("/api/prompts")
async def get_all_prompt_templates(db: Session = Depends(get_db)):
    """获取所有提示词模板"""
    try:
        templates = PromptService.get_all_templates(db)
        template_list = []
        
        for template in templates:
            template_data = {
                'id': template.template_id,
                'name': template.name,
                'description': template.description,
                'template_content': template.template_content,
                'variables': template.variables,
                'category_mapping': template.category_mapping,
                'style': template.style,
                'is_active': template.is_active,
                'is_built_in': template.is_built_in,
                'usage_count': template.usage_count,
                'created_at': template.created_at.isoformat() if template.created_at else None,
                'updated_at': template.updated_at.isoformat() if template.updated_at else None
            }
            template_list.append(template_data)
        
        return {
            "status": "success",
            "templates": template_list,
            "count": len(template_list)
        }
    except Exception as e:
        logger.error(f"获取提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取模板失败: {str(e)}")

@app.get("/api/prompts/{template_id}")
async def get_prompt_template(template_id: str, db: Session = Depends(get_db)):
    """获取指定的提示词模板"""
    try:
        template = PromptService.get_template(db, template_id)
        if not template:
            raise HTTPException(status_code=404, detail=f"模板 '{template_id}' 不存在")
        
        template_data = {
            'id': template.template_id,
            'name': template.name,
            'description': template.description,
            'template_content': template.template_content,
            'variables': template.variables,
            'category_mapping': template.category_mapping,
            'style': template.style,
            'is_active': template.is_active,
            'is_built_in': template.is_built_in,
            'usage_count': template.usage_count,
            'created_at': template.created_at.isoformat() if template.created_at else None,
            'updated_at': template.updated_at.isoformat() if template.updated_at else None
        }
        
        return {
            "status": "success",
            "template": template_data
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取模板失败: {str(e)}")

@app.post("/api/prompts")
async def create_prompt_template(request: Request, db: Session = Depends(get_db)):
    """创建新的提示词模板"""
    try:
        data = await request.json()
        template_id = data.get('id')
        template_data = data.get('template_data', {})
        
        if not template_id:
            raise HTTPException(status_code=400, detail="缺少模板ID")
        
        # 添加模板ID到数据中
        template_data['template_id'] = template_id
        
        template = PromptService.create_template(db, template_data)
        
        return {
            "status": "success",
            "message": f"模板 '{template_id}' 创建成功",
            "template_id": template.template_id
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"创建提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"创建模板失败: {str(e)}")

@app.put("/api/prompts/{template_id}")
async def update_prompt_template(template_id: str, request: Request, db: Session = Depends(get_db)):
    """更新提示词模板"""
    try:
        data = await request.json()
        template_data = data.get('template_data', {})
        
        template = PromptService.update_template(db, template_id, template_data)
        
        return {
            "status": "success",
            "message": f"模板 '{template_id}' 更新成功",
            "template_id": template.template_id
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"更新提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"更新模板失败: {str(e)}")

@app.delete("/api/prompts/{template_id}")
async def delete_prompt_template(template_id: str, db: Session = Depends(get_db)):
    """删除提示词模板"""
    try:
        result = PromptService.delete_template(db, template_id)
        
        return {
            "status": "success",
            "message": f"模板 '{template_id}' 删除成功"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"删除提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除模板失败: {str(e)}")

@app.post("/api/prompts/{template_id}/test")
async def test_prompt_template(template_id: str, request: Request, db: Session = Depends(get_db)):
    """测试提示词模板"""
    try:
        data = await request.json()
        test_data = data.get('test_data', {})
        
        result = PromptService.test_template(db, template_id, test_data)
        
        return {
            "status": result['status'],
            "prompt": result.get('prompt'),
            "test_data": result.get('template_data'),
            "variables_used": result.get('variables_used'),
            "error": result.get('error')
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"测试提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"测试模板失败: {str(e)}")

@app.post("/api/prompts/export")
async def export_prompt_templates(db: Session = Depends(get_db)):
    """导出所有提示词模板"""
    try:
        export_data = PromptService.export_templates(db)
        
        return {
            "status": "success",
            "message": "模板导出成功",
            "data": export_data
        }
    except Exception as e:
        logger.error(f"导出提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"导出模板失败: {str(e)}")

@app.post("/api/prompts/import")
async def import_prompt_templates(request: Request, db: Session = Depends(get_db)):
    """导入提示词模板"""
    try:
        data = await request.json()
        import_data = data.get('import_data', {})
        overwrite = data.get('overwrite', False)
        
        result = PromptService.import_templates(db, import_data, overwrite)
        
        return {
            "status": "success",
            "message": f"导入完成：导入 {result['imported']} 个，跳过 {result['skipped']} 个，错误 {result['errors']} 个",
            "imported": result['imported'],
            "skipped": result['skipped'],
            "errors": result['errors'],
            "error_details": result['error_details']
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"导入提示词模板失败: {e}")
        raise HTTPException(status_code=500, detail=f"导入模板失败: {str(e)}")

@app.get("/api/prompts/stats")
async def get_prompt_statistics(db: Session = Depends(get_db)):
    """获取提示词使用统计"""
    try:
        stats = PromptService.get_template_statistics(db)
        
        return {
            "status": "success",
            "statistics": stats
        }
    except Exception as e:
        logger.error(f"获取提示词统计失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")

# ========== 收集管理API ==========

@app.get("/api/collection/platforms")
async def get_available_platforms():
    """获取可用平台列表"""
    try:
        platforms = {}
        for platform, config in collection_manager.platform_configs.items():
            platforms[platform] = {
                "name": platform.capitalize(),
                "enabled": config.enabled,
                "priority": config.priority,
                "max_items": config.max_items,
                "retry_times": config.retry_times,
                "use_selenium": config.use_selenium,
                "rate_limit": config.rate_limit
            }
        
        return {
            "status": "success",
            "platforms": platforms,
            "enabled_count": len(collection_manager.get_enabled_platforms())
        }
    except Exception as e:
        logger.error(f"获取平台列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info("热搜爬虫系统启动中...")
    
    # 初始化默认提示词模板
    try:
        db = next(get_db())
        init_default_templates(db)
        logger.info("默认提示词模板初始化完成")
    except Exception as e:
        logger.error(f"初始化提示词模板失败: {e}")
    
    # 启动定时调度器
    start_scheduler()
    
    # 执行一次初始抓取
    try:
        await run_immediate_scrape()
        logger.info("初始数据抓取完成")
    except Exception as e:
        logger.error(f"初始抓取失败: {e}")
    
    logger.info("热搜爬虫系统启动完成")

@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    logger.info("热搜爬虫系统关闭")

if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("API_PORT", 8000))
    debug = os.getenv("DEBUG", "True").lower() == "true"
    
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=port,
        reload=debug,
        log_level="info"
    )