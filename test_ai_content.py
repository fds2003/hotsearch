#!/usr/bin/env python3
"""
测试AI内容生成功能
"""
import asyncio
import logging
from ai_content_generator import ai_content_generator
from database import SessionLocal, HotSearch
from datetime import datetime

# 设置日志级别
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_single_content_generation():
    """测试单个内容生成"""
    print("\n🧪 测试单个AI内容生成...")
    
    # 测试数据
    test_hot_search = {
        "id": 999,
        "platform": "weibo",
        "title": "人工智能技术新突破",
        "category": "科技",
        "heat_value": "100万",
        "description": "最新的人工智能技术取得重大进展"
    }
    
    try:
        content = await ai_content_generator.generate_spoken_content(test_hot_search)
        
        print(f"📝 原标题: {test_hot_search['title']}")
        print(f"🎯 分类: {test_hot_search['category']}")
        print(f"🤖 生成的口述内容: {content}")
        print(f"📊 内容长度: {len(content)} 字")
        print(f"🔧 生成器: {test_hot_search.get('content_generator', 'fallback')}")
        
        return True
        
    except Exception as e:
        print(f"❌ 单个内容生成失败: {e}")
        return False

async def test_batch_content_generation():
    """测试批量内容生成"""
    print("\n🧪 测试批量AI内容生成...")
    
    # 测试数据
    test_hot_searches = [
        {
            "id": 1001,
            "platform": "weibo",
            "title": "明星恋情曝光",
            "category": "娱乐",
            "heat_value": "500万",
            "description": "某知名明星恋情被曝光"
        },
        {
            "id": 1002,
            "platform": "zhihu",
            "title": "新能源汽车技术发展",
            "category": "科技",
            "heat_value": "200万",
            "description": "新能源汽车技术的最新发展"
        },
        {
            "id": 1003,
            "platform": "bilibili",
            "title": "电竞比赛精彩回顾",
            "category": "体育",
            "heat_value": "300万",
            "description": "昨日电竞比赛精彩瞬间回顾"
        },
        {
            "id": 1004,
            "platform": "baidu",
            "title": "经济政策新动向",
            "category": "社会",
            "heat_value": "150万",
            "description": "最新经济政策发布"
        },
        {
            "id": 1005,
            "platform": "xiaohongshu",
            "title": "春季护肤小贴士",
            "category": "时尚",
            "heat_value": "80万",
            "description": "春季护肤的实用小贴士"
        }
    ]
    
    try:
        processed_searches = await ai_content_generator.batch_generate_content(test_hot_searches)
        
        print(f"📊 成功处理 {len(processed_searches)} 个热搜")
        print("\n📋 生成结果:")
        
        for i, item in enumerate(processed_searches, 1):
            print(f"\n{i}. [{item['platform']}] {item['title']}")
            print(f"   分类: {item['category']}")
            print(f"   AI内容: {item.get('ai_spoken_content', '未生成')[:100]}...")
            print(f"   生成器: {item.get('content_generator', 'unknown')}")
        
        return True
        
    except Exception as e:
        print(f"❌ 批量内容生成失败: {e}")
        return False

def test_database_integration():
    """测试数据库集成"""
    print("\n🧪 测试数据库集成...")
    
    db = SessionLocal()
    
    try:
        # 查询最新的热搜数据
        recent_searches = db.query(HotSearch).order_by(HotSearch.created_at.desc()).limit(3).all()
        
        if not recent_searches:
            print("⚠️  数据库中没有热搜数据，请先运行爬虫")
            return False
        
        print(f"📊 从数据库获取到 {len(recent_searches)} 个热搜")
        
        for hs in recent_searches:
            print(f"\n🔍 热搜: {hs.title}")
            print(f"   平台: {hs.platform}")
            print(f"   分类: {hs.category}")
            
            if hs.ai_spoken_content:
                print(f"   ✅ 已有AI内容: {hs.ai_spoken_content[:50]}...")
                print(f"   生成时间: {hs.content_generated_at}")
                print(f"   生成器: {hs.content_generator}")
            else:
                print(f"   ❌ 尚未生成AI内容")
        
        return True
        
    except Exception as e:
        print(f"❌ 数据库测试失败: {e}")
        return False
        
    finally:
        db.close()

def test_content_templates():
    """测试不同分类的内容模板"""
    print("\n🧪 测试内容模板...")
    
    categories = ['娱乐', '科技', '体育', '社会', '财经', '健康', '教育', '游戏', '美食', '时尚', '旅游', '其他']
    
    for category in categories:
        template = ai_content_generator.get_template_by_category(category)
        print(f"📝 {category}: 使用模板 {template.split('】')[0].split('【')[-1] if '】' in template else 'general'}")
    
    return True

async def main():
    """主测试函数"""
    print("=" * 60)
    print("🤖 AI内容生成功能 - 全面测试")
    print("=" * 60)
    
    tests = [
        ("内容模板", test_content_templates),
        ("数据库集成", test_database_integration),
        ("单个内容生成", test_single_content_generation),
        ("批量内容生成", test_batch_content_generation),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n{'='*20} {test_name} {'='*20}")
        
        try:
            if asyncio.iscoroutinefunction(test_func):
                result = await test_func()
            else:
                result = test_func()
            
            results[test_name] = result
            status = "✅ 通过" if result else "❌ 失败"
            print(f"\n{status} {test_name}测试完成")
            
        except Exception as e:
            print(f"\n❌ {test_name}测试异常: {e}")
            results[test_name] = False
    
    # 输出测试总结
    print(f"\n{'='*60}")
    print("📊 测试结果总结:")
    print("-" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print("-" * 60)
    print(f"🎯 总体结果: {passed}/{total} 测试通过")
    
    if passed == total:
        print("🎉 所有测试通过！AI内容生成功能正常工作")
        print("\n💡 使用提示:")
        print("1. 访问 http://localhost:8000 查看Web界面")
        print("2. 点击 '生成AI内容' 按钮批量生成内容")
        print("3. 点击每个热搜的 '查看AI内容' 查看生成的口述内容")
        print("4. 使用 '复制内容' 和 '试听' 功能测试数字人播报")
    else:
        print("⚠️  部分测试失败，请检查配置和依赖")
        print("💡 提示: 如果AI API不可用，系统会使用备用模板生成内容")

if __name__ == "__main__":
    asyncio.run(main())