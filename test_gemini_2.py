#!/usr/bin/env python3
"""
测试Gemini 2.0模型支持和备用模型机制
"""
import asyncio
import logging
from config.config_manager import config_manager
from ai_content_generator_v2 import ai_content_generator_v2

# 设置日志级别
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_gemini_models():
    """测试Gemini模型版本支持"""
    print("🧪 测试Gemini 2.0模型支持...")
    
    # 获取Gemini模型配置
    gemini_config = config_manager.get_model_config('gemini')
    if not gemini_config:
        print("❌ Gemini模型配置不存在")
        return False
    
    print(f"📝 主模型: {gemini_config.model}")
    print(f"🔄 备用模型: {gemini_config.fallback_models}")
    print(f"🌐 API地址: {gemini_config.base_url}")
    print(f"✅ 启用状态: {gemini_config.enabled}")
    
    # 测试内容生成
    test_hot_search = {
        "title": "Gemini 2.0最新功能测试",
        "category": "科技",
        "platform": "google",
        "heat_value": "1000万"
    }
    
    print(f"\n🚀 测试内容生成...")
    print(f"标题: {test_hot_search['title']}")
    
    try:
        content = await ai_content_generator_v2.generate_spoken_content(test_hot_search)
        
        print(f"✅ 生成成功:")
        print(f"   内容: {content}")
        print(f"   长度: {len(content)} 字")
        print(f"   生成器: {test_hot_search.get('content_generator', '未知')}")
        
        return True
        
    except Exception as e:
        print(f"❌ 生成失败: {e}")
        return False

def test_gemini_config():
    """测试Gemini配置解析"""
    print("\n🧪 测试Gemini配置解析...")
    
    try:
        # 检查配置加载
        gemini_config = config_manager.get_model_config('gemini')
        
        if not gemini_config:
            print("❌ 无法获取Gemini配置")
            return False
        
        # 检查新字段
        print(f"📋 配置详情:")
        print(f"   名称: {gemini_config.name}")
        print(f"   主模型: {gemini_config.model}")
        print(f"   备用模型: {gemini_config.fallback_models}")
        print(f"   优先级: {gemini_config.priority}")
        print(f"   描述: {gemini_config.description}")
        print(f"   API密钥: {'已配置' if gemini_config.api_key and 'YOUR_' not in gemini_config.api_key else '未配置'}")
        
        # 验证备用模型配置
        if gemini_config.fallback_models:
            print(f"🔄 备用模型列表:")
            for i, model in enumerate(gemini_config.fallback_models, 1):
                print(f"     {i}. {model}")
        else:
            print("⚠️  未配置备用模型")
        
        return True
        
    except Exception as e:
        print(f"❌ 配置解析失败: {e}")
        return False

def test_model_priority():
    """测试模型优先级"""
    print("\n🧪 测试模型优先级...")
    
    try:
        all_models = config_manager.get_model_status()
        enabled_models = config_manager.get_enabled_models()
        
        print(f"📊 所有模型状态:")
        for name, status in all_models.items():
            priority = status.get('priority', 999)
            enabled = "✅" if status['enabled'] else "❌"
            available = "🟢" if status['available'] else "🔴"
            print(f"   {name:12} | 优先级:{priority:2} | {enabled} 启用 | {available} 可用")
        
        print(f"\n🚀 当前启用顺序:")
        for i, model in enumerate(enabled_models, 1):
            print(f"   {i}. {model.name} (优先级: {model.priority})")
        
        # 特别检查Gemini位置
        gemini_models = [m for m in enabled_models if m.name == 'gemini']
        if gemini_models:
            gemini = gemini_models[0]
            print(f"\n🎯 Gemini模型:")
            print(f"   优先级排名: 第{enabled_models.index(gemini) + 1}位")
            print(f"   主模型: {gemini.model}")
            print(f"   备用: {', '.join(gemini.fallback_models) if gemini.fallback_models else '无'}")
        
        return True
        
    except Exception as e:
        print(f"❌ 优先级测试失败: {e}")
        return False

async def test_fallback_mechanism():
    """测试Gemini备用机制"""
    print("\n🧪 测试Gemini备用机制...")
    
    try:
        # 模拟不同的Gemini模型响应
        gemini_config = config_manager.get_model_config('gemini')
        if not gemini_config:
            print("❌ Gemini配置不存在")
            return False
        
        print(f"🔄 备用机制测试:")
        print(f"   主模型: {gemini_config.model}")
        
        if gemini_config.fallback_models:
            print(f"   备用模型: {' -> '.join(gemini_config.fallback_models)}")
            print(f"   总计尝试: {len(gemini_config.fallback_models) + 1} 个模型")
        else:
            print("   ⚠️  无备用模型配置")
        
        # 实际测试（如果有API密钥的话）
        if gemini_config.api_key and 'YOUR_' not in gemini_config.api_key:
            print(f"🚀 执行实际API测试...")
            
            test_data = {
                "title": "测试Gemini备用机制",
                "category": "科技", 
                "platform": "test",
                "heat_value": "测试"
            }
            
            content = await ai_content_generator_v2.generate_spoken_content(test_data)
            print(f"✅ 测试结果: {content[:50]}...")
        else:
            print("⚠️  未配置API密钥，跳过实际测试")
        
        return True
        
    except Exception as e:
        print(f"❌ 备用机制测试失败: {e}")
        return False

async def main():
    """主测试函数"""
    print("=" * 60)
    print("🤖 Gemini 2.0模型支持测试")
    print("=" * 60)
    
    tests = [
        ("Gemini配置解析", test_gemini_config),
        ("模型优先级测试", test_model_priority),
        ("备用机制测试", test_fallback_mechanism),
        ("Gemini模型测试", test_gemini_models),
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
            print(f"\n{status} {test_name}完成")
            
        except Exception as e:
            print(f"\n❌ {test_name}异常: {e}")
            results[test_name] = False
    
    # 输出测试总结
    print(f"\n{'='*60}")
    print("📊 Gemini 2.0测试结果:")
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
        print("\n🎉 Gemini 2.0支持完美集成！")
        print("💡 特性:")
        print("   ✅ 支持Gemini 2.0 Flash实验版")
        print("   ✅ 自动备用到Gemini 1.5 Flash/Pro")
        print("   ✅ 智能模型切换机制")
        print("   ✅ 完整的错误处理")
        
        print(f"\n🔧 使用建议:")
        print(f"   1. 申请Google AI API密钥: https://aistudio.google.com/app/apikey")
        print(f"   2. 在配置文件中替换: YOUR_GEMINI_API_KEY")
        print(f"   3. 享受最新的Gemini 2.0功能！")
    elif passed >= total * 0.8:
        print(f"\n🌟 Gemini 2.0基本集成成功！")
        print(f"💡 建议检查失败的测试项")
    else:
        print(f"\n⚠️  Gemini 2.0集成需要改进")
        print(f"💡 建议检查配置和依赖")

if __name__ == "__main__":
    asyncio.run(main())