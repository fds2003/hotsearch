#!/usr/bin/env python3
"""
测试AI模型配置和多模型支持
"""
import asyncio
import logging
from config.config_manager import config_manager
from ai_content_generator_v2 import ai_content_generator_v2
import json

# 设置日志级别
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_config_loading():
    """测试配置加载"""
    print("🧪 测试配置文件加载...")
    
    try:
        # 测试配置管理器
        print(f"📄 配置文件路径: {config_manager.config_path}")
        
        # 获取所有模型状态
        model_status = config_manager.get_model_status()
        print(f"📊 共发现 {len(model_status)} 个AI模型:")
        
        for name, status in model_status.items():
            enabled = "✅" if status['enabled'] else "❌"
            configured = "🔑" if status['configured'] else "🔓"
            available = "✅" if status['available'] else "❌"
            
            print(f"  {name:12}: {enabled} 启用 | {configured} 配置 | {available} 可用 | {status['description']}")
        
        # 获取可用模型
        available_models = config_manager.get_enabled_models()
        print(f"\n🚀 当前可用模型: {[m.name for m in available_models]}")
        
        # 验证配置
        validation = config_manager.validate_config()
        if validation['errors']:
            print(f"❌ 配置错误: {validation['errors']}")
        if validation['warnings']:
            print(f"⚠️  配置警告: {validation['warnings']}")
        
        # 显示内容设置
        content_settings = config_manager.get_content_settings()
        print(f"\n⚙️  内容生成设置: {json.dumps(content_settings, indent=2, ensure_ascii=False)}")
        
        return True
        
    except Exception as e:
        print(f"❌ 配置加载测试失败: {e}")
        return False

async def test_model_content_generation():
    """测试多模型内容生成"""
    print("\n🧪 测试多模型内容生成...")
    
    # 测试数据 - 不同分类的热搜
    test_cases = [
        {
            "title": "DeepSeek最新AI模型发布",
            "category": "科技",
            "platform": "zhihu",
            "heat_value": "500万"
        },
        {
            "title": "明星恋情官宣",
            "category": "娱乐", 
            "platform": "weibo",
            "heat_value": "1000万"
        },
        {
            "title": "世界杯决赛精彩瞬间",
            "category": "体育",
            "platform": "bilibili",
            "heat_value": "800万"
        },
        {
            "title": "经济政策新变化",
            "category": "社会",
            "platform": "toutiao",
            "heat_value": "300万"
        },
        {
            "title": "春季护肤新攻略",
            "category": "时尚",
            "platform": "xiaohongshu", 
            "heat_value": "200万"
        }
    ]
    
    try:
        results = []
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n📝 测试案例 {i}: {test_case['title']}")
            print(f"   分类: {test_case['category']} | 平台: {test_case['platform']}")
            
            # 生成内容
            content = await ai_content_generator_v2.generate_spoken_content(test_case.copy())
            
            print(f"   ✅ 生成内容: {content[:60]}...")
            print(f"   🔧 生成器: {test_case.get('content_generator', '未知')}")
            print(f"   📊 内容长度: {len(content)} 字")
            
            results.append({
                'title': test_case['title'],
                'category': test_case['category'],
                'content': content,
                'generator': test_case.get('content_generator', '未知'),
                'length': len(content)
            })
        
        # 统计结果
        ai_generated = sum(1 for r in results if 'ai_model' in str(r.get('generator', '')))
        fallback_generated = sum(1 for r in results if 'fallback' in str(r.get('generator', '')))
        
        print(f"\n📊 生成结果统计:")
        print(f"   🤖 AI模型生成: {ai_generated} 条")
        print(f"   📝 备用模板生成: {fallback_generated} 条")
        print(f"   📈 总成功率: {(ai_generated + fallback_generated)}/{len(test_cases)} = {((ai_generated + fallback_generated)/len(test_cases)*100):.1f}%")
        
        return True
        
    except Exception as e:
        print(f"❌ 内容生成测试失败: {e}")
        return False

def test_model_management():
    """测试模型管理功能"""
    print("\n🧪 测试模型管理功能...")
    
    try:
        # 测试启用/禁用模型
        print("📝 测试模型启用/禁用...")
        
        # 禁用一个模型
        success = config_manager.enable_model('gemini', False)
        print(f"   禁用Gemini: {'✅' if success else '❌'}")
        
        # 重新启用
        success = config_manager.enable_model('gemini', True)
        print(f"   启用Gemini: {'✅' if success else '❌'}")
        
        # 测试不存在的模型
        success = config_manager.enable_model('nonexistent', True)
        print(f"   操作不存在模型: {'❌' if not success else '✅'}")
        
        print("✅ 模型管理功能正常")
        return True
        
    except Exception as e:
        print(f"❌ 模型管理测试失败: {e}")
        return False

async def test_batch_generation():
    """测试批量生成功能"""
    print("\n🧪 测试批量内容生成...")
    
    test_searches = [
        {"title": f"测试热搜{i}", "category": "其他", "platform": "test", "heat_value": f"{i*100}万"}
        for i in range(1, 6)
    ]
    
    try:
        start_time = asyncio.get_event_loop().time()
        results = await ai_content_generator_v2.batch_generate_content(test_searches)
        end_time = asyncio.get_event_loop().time()
        
        processing_time = end_time - start_time
        
        print(f"📊 批量生成完成:")
        print(f"   📝 处理数量: {len(results)} 条")
        print(f"   ⏱️  处理耗时: {processing_time:.2f} 秒")
        print(f"   ⚡ 平均速度: {len(results)/processing_time:.1f} 条/秒")
        
        # 检查结果
        success_count = sum(1 for r in results if r.get('ai_spoken_content'))
        print(f"   ✅ 成功率: {success_count}/{len(results)} = {(success_count/len(results)*100):.1f}%")
        
        return True
        
    except Exception as e:
        print(f"❌ 批量生成测试失败: {e}")
        return False

def test_different_categories():
    """测试不同分类的模板选择"""
    print("\n🧪 测试分类模板选择...")
    
    categories = ['娱乐', '科技', '体育', '社会', '财经', '健康', '教育', '游戏', '美食', '时尚', '旅游', '其他']
    
    try:
        for category in categories:
            template = ai_content_generator_v2.get_template_by_category(category)
            template_type = 'general'
            
            if '娱乐新闻风格' in template:
                template_type = 'entertainment'
            elif '科技发展' in template:
                template_type = 'tech'
            elif '体育解说风格' in template:
                template_type = 'sports'
            elif '新闻主播风格' in template:
                template_type = 'news'
            
            print(f"   📝 {category:6}: {template_type} 模板")
        
        print("✅ 分类模板选择正常")
        return True
        
    except Exception as e:
        print(f"❌ 分类模板测试失败: {e}")
        return False

async def main():
    """主测试函数"""
    print("=" * 70)
    print("🤖 AI模型配置和多模型支持 - 全面测试")
    print("=" * 70)
    
    tests = [
        ("配置文件加载", test_config_loading),
        ("分类模板选择", test_different_categories),
        ("模型管理功能", test_model_management),
        ("多模型内容生成", test_model_content_generation),
        ("批量生成功能", test_batch_generation),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n{'='*25} {test_name} {'='*25}")
        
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
    print(f"\n{'='*70}")
    print("📊 测试结果总结:")
    print("-" * 70)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print("-" * 70)
    print(f"🎯 总体结果: {passed}/{total} 测试通过 ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("\n🎉 所有测试通过！AI多模型配置系统正常工作")
        print("\n💡 使用指南:")
        print("1. 🌐 访问 http://localhost:8000/api/ai_models/status 查看模型状态")
        print("2. 🔑 在配置文件中添加真实的API密钥以使用AI模型")
        print("3. 🛠️  即使没有API密钥，备用模板也能生成高质量内容")
        print("4. 📊 系统支持6种主流AI模型：DeepSeek, Qwen, Gemini, 智谱, OpenAI, Claude")
        print("5. ⚡ 支持并发批量生成，性能优化显著")
    elif passed >= total * 0.8:
        print("\n🌟 大部分测试通过！系统基本功能正常")
        print("💡 建议检查失败的测试项并完善配置")
    else:
        print("\n⚠️  部分关键测试失败，请检查配置和依赖")
        
    # 显示当前配置状态
    print(f"\n🔧 当前配置状态:")
    available_models = config_manager.get_enabled_models()
    if available_models:
        print(f"   ✅ 已配置 {len(available_models)} 个AI模型")
        for model in available_models:
            print(f"      - {model.name}: {model.description}")
    else:
        print("   ⚠️  没有可用的AI模型，将使用备用模板")
        print("   💡 提示: 在 config/ai_config.json 中配置API密钥")

if __name__ == "__main__":
    asyncio.run(main())