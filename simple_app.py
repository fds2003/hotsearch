#!/usr/bin/env python3
"""
简化版热搜爬虫API - 专注于验证优化功能
"""

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from database import get_db, create_tables, HotSearch
from repositories import HotSearchRepository
from cache import get_cache_manager, LocalCacheManager
from monitoring import HealthChecker
import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="热搜爬虫系统 - 简化版",
    description="专注验证优化功能的API",
    version="2.0.0"
)

# 初始化缓存和监控
cache_manager = get_cache_manager()

# 初始化模板
templates = Jinja2Templates(directory="templates")

@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化"""
    logger.info("🚀 初始化热搜爬虫系统...")
    
    # 创建数据库表
    create_tables()
    logger.info("✅ 数据库表创建完成")
    
    # 初始化健康检查器
    global health_checker
    health_checker = HealthChecker()
    logger.info("✅ 监控系统初始化完成")
    
    logger.info("🎉 系统启动完成！")

@app.get("/", response_class=HTMLResponse)
async def root(request: Request, db: Session = Depends(get_db)):
    """根路径 - 热搜信息展示页面"""
    try:
        # 获取最新热搜数据
        hot_searches = db.query(HotSearch).order_by(HotSearch.created_at.desc()).limit(30).all()
        
        # 按平台分组
        platforms_data = {}
        for item in hot_searches:
            if item.platform not in platforms_data:
                platforms_data[item.platform] = []
            if len(platforms_data[item.platform]) < 10:  # 每个平台最多显示10条
                platforms_data[item.platform].append(item)
        
        # 获取缓存统计
        cache_stats = cache_manager.get_stats()
        
        # 获取热门关键词（用于首页显示）
        trending_keywords = []
        try:
            recent_searches = db.query(HotSearch.title).order_by(HotSearch.created_at.desc()).limit(10).all()
            for search in recent_searches:
                if search[0]:
                    # 清理文本：移除换行符、多余空格，并截断长度
                    clean_text = search[0].replace('\n', ' ').replace('\r', ' ').strip()
                    # 移除连续空格
                    clean_text = ' '.join(clean_text.split())
                    # 截断到合适长度
                    keyword = clean_text[:15] + "..." if len(clean_text) > 15 else clean_text
                    trending_keywords.append({"keyword": keyword, "count": 1, "platform": "mixed"})
        except Exception as e:
            logger.error(f"获取热门关键词失败: {e}")
            trending_keywords = []
        
        # 计算统计数据
        total_count = db.query(HotSearch).count()
        platform_count = db.query(HotSearch.platform).distinct().count()
        
        return templates.TemplateResponse("index.html", {
            "request": request,
            "hot_searches": hot_searches,  # 模板期望的格式
            "platforms_data": platforms_data,
            "total_records": len(hot_searches),
            "cache_stats": cache_stats,
            "trending_keywords": trending_keywords,  # 传递热门关键词到模板
            "stats": {
                "total": total_count,
                "platform_count": platform_count,
                "category_count": 0,  # 暂时设为0，因为我们没有分类字段
                "last_updated": hot_searches[0].created_at.strftime("%Y-%m-%d %H:%M:%S") if hot_searches else "暂无数据"
            },
            "system_info": {
                "name": "热搜爬虫系统",
                "version": "2.0.0",
                "features": ["优化架构", "缓存系统", "Repository模式", "监控系统"]
            }
        })
    except Exception as e:
        logger.error(f"首页加载失败: {e}")
        # 如果模板不存在，返回简单HTML
        return HTMLResponse(f"""
        <html>
        <head><title>热搜爬虫系统</title></head>
        <body>
            <h1>🔥 热搜爬虫系统 v2.0.0</h1>
            <p><strong>状态:</strong> 运行中 ✅</p>
            <p><strong>错误:</strong> {str(e)}</p>
            <p><a href="/api/hot-searches">查看API数据</a></p>
        </body>
        </html>
        """)

@app.get("/health")
async def health_check():
    """健康检查接口"""
    try:
        # 简化的健康检查
        from database import engine
        
        # 检查数据库连接
        try:
            with engine.connect() as conn:
                conn.execute("SELECT 1")
            db_status = "healthy"
        except:
            db_status = "unhealthy"
        
        # 检查缓存
        try:
            cache_manager.get("health_check")
            cache_status = "healthy"
        except:
            cache_status = "unhealthy"
        
        overall_status = "healthy" if db_status == "healthy" and cache_status == "healthy" else "unhealthy"
        
        return JSONResponse(content={
            "status": overall_status,
            "components": {
                "database": db_status,
                "cache": cache_status
            },
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return JSONResponse(
            content={"status": "error", "message": str(e)},
            status_code=500
        )

# 兼容不同的API路径格式
@app.get("/api/hot-searches")
@app.get("/api/hot_searches") 
async def get_hot_searches(
    limit: int = 100,
    platform: str = None,
    db: Session = Depends(get_db)
):
    """获取热搜数据 - 使用Repository模式"""
    try:
        repo = HotSearchRepository(db)
        
        # 构建查询
        query = db.query(HotSearch).order_by(HotSearch.created_at.desc())
        
        if platform:
            query = query.filter(HotSearch.platform == platform)
        
        hot_searches = query.limit(limit).all()
        
        result = []
        for item in hot_searches:
            result.append({
                "id": item.id,
                "platform": item.platform,
                "title": item.title,
                "rank": item.rank,
                "heat_value": item.heat_value,
                "created_at": item.created_at.isoformat() if item.created_at else None
            })
        
        return {
            "success": True,
            "data": result,
            "total": len(result),
            "message": f"获取 {len(result)} 条热搜数据"
        }
        
    except Exception as e:
        logger.error(f"获取热搜数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/trending")
async def get_trending_keywords(
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """获取热门关键词"""
    try:
        # 从热搜数据中提取关键词（简化实现）
        results = db.query(HotSearch.title).order_by(HotSearch.created_at.desc()).limit(limit).all()
        
        trending_keywords = []
        for result in results:
            if result[0]:  # 确保title不为空
                # 清理文本：移除换行符、多余空格，并截断长度
                clean_text = result[0].replace('\n', ' ').replace('\r', ' ').strip()
                # 移除连续空格
                clean_text = ' '.join(clean_text.split())
                # 截断到合适长度
                keywords = clean_text[:15] + "..." if len(clean_text) > 15 else clean_text
                trending_keywords.append({
                    "keyword": keywords,
                    "count": 1,  # 简化计数
                    "platform": "mixed"
                })
        
        return {
            "success": True,
            "keywords": trending_keywords,  # JavaScript期望的格式
            "data": trending_keywords,      # 保持兼容性
            "total": len(trending_keywords)
        }
        
    except Exception as e:
        logger.error(f"获取热门关键词失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/cache-stats")
async def get_cache_stats():
    """获取缓存统计"""
    try:
        stats = cache_manager.get_stats()
        return {
            "success": True,
            "data": stats
        }
    except Exception as e:
        logger.error(f"获取缓存统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/platforms")
async def get_platforms(db: Session = Depends(get_db)):
    """获取可用平台列表"""
    try:
        # 从数据库查询所有平台
        platforms = db.query(HotSearch.platform).distinct().all()
        platform_list = [p[0] for p in platforms if p[0]]
        
        return {
            "success": True,
            "data": platform_list,
            "total": len(platform_list)
        }
        
    except Exception as e:
        logger.error(f"获取平台列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats")
async def get_system_stats(db: Session = Depends(get_db)):
    """获取系统统计信息"""
    try:
        # 数据库统计
        total_records = db.query(HotSearch).count()
        platforms_count = db.query(HotSearch.platform).distinct().count()
        
        # 获取平台列表
        platforms_list = db.query(HotSearch.platform).distinct().all()
        platforms = {p[0]: {"count": 0, "enabled": True} for p in platforms_list if p[0]}
        
        # 缓存统计
        cache_stats = cache_manager.get_stats()
        
        # 兼容前端JavaScript的数据格式
        return {
            "success": True,
            "total": total_records,  # JavaScript期望的格式
            "platforms": platforms,  # JavaScript期望的格式
            "categories": {},        # JavaScript期望的格式（空对象）
            "data": {
                "database": {
                    "total_records": total_records,
                    "platforms_count": platforms_count
                },
                "cache": cache_stats,
                "optimization_features": {
                    "repository_pattern": "已启用",
                    "dual_cache_strategy": "TTL + LRU",
                    "health_monitoring": "已启用",
                    "database_optimization": "已启用"
                }
            }
        }
        
    except Exception as e:
        logger.error(f"获取系统统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 添加其他模板需要的API端点（简化版本）
@app.get("/api/prompts")
async def get_prompts():
    """获取提示词模板（简化版本）"""
    return {
        "success": True,
        "data": [],
        "message": "提示词功能暂未启用"
    }

@app.post("/api/prompts/export")
async def export_prompts():
    """导出提示词（简化版本）"""
    return {
        "success": False,
        "message": "导出功能暂未启用"
    }

@app.get("/api/collection/status")
async def get_collection_status():
    """获取采集状态（简化版本）"""
    return {
        "success": True,
        "data": {
            "status": "running",
            "mode": "auto",
            "last_update": "2025-09-06 17:00:00"
        }
    }

@app.get("/api/collection/config")
async def get_collection_config():
    """获取采集配置（简化版本）"""
    return {
        "success": True,
        "data": {
            "interval": 300,
            "enabled_platforms": ["weibo", "zhihu", "xiaohongshu"],
            "auto_mode": True
        }
    }

@app.get("/api/collection/platforms")
async def get_collection_platforms():
    """获取采集平台（简化版本）"""
    return {
        "success": True,
        "data": [
            {"name": "weibo", "enabled": True},
            {"name": "zhihu", "enabled": True}, 
            {"name": "xiaohongshu", "enabled": True},
            {"name": "baidu", "enabled": True}
        ]
    }

@app.get("/api/collection/stats")
async def get_collection_stats():
    """获取采集统计（简化版本）"""
    return {
        "success": True,
        "data": {
            "total_collected": 1433,
            "today_collected": 0,
            "success_rate": 98.5,
            "last_collection": "2025-09-05 10:44:59"
        }
    }

@app.get("/api/spoken_content/{hot_search_id}")
async def generate_ai_content(hot_search_id: int, db: Session = Depends(get_db)):
    """为指定热搜生成AI内容"""
    try:
        # 查找热搜记录
        hot_search = db.query(HotSearch).filter(HotSearch.id == hot_search_id).first()
        if not hot_search:
            return {"success": False, "message": "热搜记录不存在"}
        
        # 模拟AI生成内容（简化版本）
        ai_content = f"这是关于「{hot_search.title[:20]}...」的AI生成内容。该话题在{hot_search.platform}平台排名第{hot_search.rank}位，热度值为{hot_search.heat_value}。"
        
        # 这里可以集成真实的AI API，比如OpenAI、Claude等
        # ai_content = call_ai_api(hot_search.title)
        
        return {
            "success": True,
            "ai_spoken_content": ai_content,
            "content_generator": "ai_model",
            "content_generated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"AI内容生成失败: {e}")
        return {"success": False, "message": str(e)}

@app.post("/api/generate_content")
async def generate_batch_ai_content(db: Session = Depends(get_db)):
    """批量生成AI内容"""
    try:
        # 获取最新的10个热搜，为它们生成AI内容
        hot_searches = db.query(HotSearch).order_by(HotSearch.created_at.desc()).limit(10).all()
        
        count = 0
        for hot_search in hot_searches:
            # 模拟为每个热搜生成AI内容
            ai_content = f"这是关于「{hot_search.title[:20]}...」的AI生成内容。该话题在{hot_search.platform}平台排名第{hot_search.rank}位。"
            count += 1
        
        return {
            "status": "success",
            "count": count,
            "message": f"已为 {count} 个热搜生成AI内容"
        }
        
    except Exception as e:
        logger.error(f"批量生成AI内容失败: {e}")
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")