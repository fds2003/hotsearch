#!/usr/bin/env python3
"""
测试所有爬虫功能（包括新增的门户网站）
"""
import asyncio
import logging
from scrapers import (
    WeiboScraper, XiaohongshuScraper, ZhihuScraper, ToutiaoScraper,
    BaiduScraper, NetEaseScraper, SinaScraper, BilibiliScraper
)

# 设置日志级别
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_scraper(scraper, name):
    """测试单个爬虫"""
    print(f"\n🧪 测试 {name} 爬虫...")
    
    try:
        hot_searches = await scraper.get_hot_searches()
        
        print(f"📊 {name} 抓取结果: 获取到 {len(hot_searches)} 条数据")
        
        if hot_searches:
            print(f"📋 {name} 前3条数据:")
            for i, item in enumerate(hot_searches[:3], 1):
                title = item['title'][:50] + ('...' if len(item['title']) > 50 else '')
                print(f"  {i}. [{item['platform']}] {title}")
                print(f"     热度: {item['heat_value']} | 分类: {item['category']}")
        else:
            print(f"⚠️  {name} 没有抓取到数据")
            
        return len(hot_searches)
        
    except Exception as e:
        print(f"❌ {name} 测试失败: {e}")
        return 0
    finally:
        await scraper.close()

async def test_all_scrapers():
    """测试所有爬虫"""
    print("🚀 开始测试所有爬虫（包括新增门户网站）...")
    
    scrapers = [
        (WeiboScraper(), "微博"),
        (XiaohongshuScraper(), "小红书"), 
        (ZhihuScraper(), "知乎"),
        (ToutiaoScraper(), "今日头条"),
        (BaiduScraper(), "百度热搜"),
        (NetEaseScraper(), "网易新闻"),
        (SinaScraper(), "新浪新闻"),
        (BilibiliScraper(), "哔哩哔哩")
    ]
    
    results = {}
    
    for scraper, name in scrapers:
        count = await test_scraper(scraper, name)
        results[name] = count
    
    print("\n📈 测试结果汇总:")
    print("-" * 60)
    total_count = 0
    working_platforms = []
    
    for platform, count in results.items():
        status = "✅" if count > 0 else "❌"
        print(f"{status} {platform:12}: {count:2} 条数据")
        total_count += count
        if count > 0:
            working_platforms.append(platform)
    
    print("-" * 60)
    print(f"📊 总计: {total_count} 条热搜数据")
    print(f"🎯 成功平台: {len(working_platforms)}/8")
    print(f"📋 工作平台: {', '.join(working_platforms)}")
    
    coverage = len(working_platforms) / len(scrapers) * 100
    print(f"📉 覆盖率: {coverage:.1f}%")
    
    if total_count > 0:
        print("\n🎉 系统运行良好！有多个平台可以正常抓取数据")
    else:
        print("\n⚠️  所有平台都未能抓取到数据，需要检查网络或反爬虫设置")
    
    return results

async def test_platform_integration():
    """测试平台集成"""
    print("\n🔧 测试平台集成功能...")
    
    from scrapers import scrape_all_platforms
    from classifier import HotSearchClassifier
    
    # 测试统一抓取接口
    print("📥 测试统一抓取接口...")
    all_data = await scrape_all_platforms()
    print(f"✅ 统一接口抓取: {len(all_data)} 条数据")
    
    # 测试分类功能
    if all_data:
        print("🏷️  测试分类功能...")
        classifier = HotSearchClassifier()
        classified_data = classifier.batch_classify(all_data[:5])
        
        print("📊 分类结果示例:")
        for item in classified_data:
            print(f"  - [{item['platform']}] {item['title'][:30]}... -> {item['category']}")
    
    print("✅ 平台集成测试完成")

if __name__ == "__main__":
    async def main():
        print("=" * 60)
        print("🔥 热搜爬虫系统 - 全平台测试")
        print("=" * 60)
        
        # 测试所有爬虫
        results = await test_all_scrapers()
        
        # 测试平台集成
        await test_platform_integration()
        
        # 给出建议
        print("\n💡 优化建议:")
        failed_platforms = [name for name, count in results.items() if count == 0]
        
        if failed_platforms:
            print("  需要优化的平台:")
            for platform in failed_platforms:
                if platform in ["百度热搜", "网易新闻", "新浪新闻"]:
                    print(f"    - {platform}: 可能需要更新选择器或API地址")
                elif platform == "哔哩哔哩":
                    print(f"    - {platform}: 可能需要登录token或调整API参数")
                else:
                    print(f"    - {platform}: 建议检查反爬虫策略")
        
        working_count = len([name for name, count in results.items() if count > 0])
        if working_count >= 6:
            print("  🌟 系统整体运行良好，大部分平台工作正常")
        elif working_count >= 4:
            print("  ⚡ 系统基本可用，建议继续优化剩余平台")
        else:
            print("  🔧 建议重点检查网络连接和反爬虫设置")
            
        print(f"\n🎯 当前系统支持 {len(results)} 个平台，{working_count} 个正常工作")
        print("🌐 访问 http://localhost:8000 查看Web界面")
    
    asyncio.run(main())