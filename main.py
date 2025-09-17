from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_, func
from database import get_db, create_tables, HotSearch
from scrapers import scrape_all_platforms
from classifier import HotSearchClassifier
from datetime import datetime, timedelta
from typing import List, Optional
import asyncio
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="热搜爬虫系统", description="多平台热搜数据抓取与展示系统")

# 创建数据库表
create_tables()

# 静态文件和模板
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# 初始化分类器
classifier = HotSearchClassifier()

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """主页"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/api/scrape")
async def trigger_scrape():
    """手动触发抓取"""
    try:
        await scrape_and_save()
        return {"status": "success", "message": "抓取完成"}
    except Exception as e:
        logger.error(f"抓取失败: {e}")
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
            "categories": {stat.category: stat.count for stat in category_stats}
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
                    if keyword:
                        keyword_count[keyword] = keyword_count.get(keyword, 0) + 1
        
        # 排序并返回前N个
        trending = sorted(keyword_count.items(), key=lambda x: x[1], reverse=True)[:limit]
        
        return {
            "keywords": [{"keyword": k, "count": c} for k, c in trending]
        }
        
    except Exception as e:
        logger.error(f"获取热门关键词失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def scrape_and_save():
    """抓取并保存数据"""
    try:
        logger.info("开始抓取热搜数据...")
        
        # 抓取所有平台数据
        hot_searches = await scrape_all_platforms()
        
        if not hot_searches:
            logger.warning("未获取到任何热搜数据")
            return
        
        # 分类处理
        classified_searches = classifier.batch_classify(hot_searches)
        
        # 保存到数据库
        db = next(get_db())
        try:
            saved_count = 0
            for hs_data in classified_searches:
                # 检查是否已存在相同的数据（根据标题和平台判断）
                existing = db.query(HotSearch).filter(
                    and_(
                        HotSearch.platform == hs_data['platform'],
                        HotSearch.title == hs_data['title'],
                        HotSearch.created_at >= datetime.utcnow() - timedelta(hours=1)
                    )
                ).first()
                
                if not existing:
                    hot_search = HotSearch(**hs_data)
                    db.add(hot_search)
                    saved_count += 1
            
            db.commit()
            logger.info(f"成功保存 {saved_count} 条热搜数据")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"抓取和保存数据失败: {e}")
        raise

@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info("热搜爬虫系统启动")
    
    # 可以在这里添加定时任务初始化
    # 例如：asyncio.create_task(schedule_scraping())

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)