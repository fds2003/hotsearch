#!/usr/bin/env python3
"""
测试提示词管理系统
"""
import asyncio
import requests
import json
from config.prompt_manager import prompt_manager

def test_prompt_manager():
    """测试提示词管理器的基础功能"""
    print("🧪 测试提示词管理器...")
    
    # 测试加载模板
    templates = prompt_manager.get_all_templates()
    print(f"✅ 加载模板数量: {len(templates)}")
    
    # 列出所有模板
    template_list = prompt_manager.get_template_list()
    print("\n📋 可用模板:")
    for template in template_list:
        print(f"  - {template['id']}: {template['name']} ({template['style']})")
    
    # 测试根据分类获取模板
    print("\n🎯 分类模板测试:")
    for category in ['娱乐', '科技', '体育', '社会']:
        template = prompt_manager.get_template_by_category(category)
        print(f"  {category} -> {template['name'] if template else '未找到'}")
    
    # 测试生成提示词
    print("\n✨ 提示词生成测试:")
    test_data = {
        'title': '人工智能技术突破',
        'category': '科技', 
        'heat_value': '1000万',
        'description': '最新AI技术在各领域取得重大进展',
        'keywords': '人工智能,技术,突破',
        'platform': 'zhihu',
        'platform_name': '知乎',
        'min_length': 50,
        'max_length': 150,
        'current_time': '2025年1月5日',
        'current_hour': 14,
        'url': 'https://test.com'
    }
    
    prompt = prompt_manager.generate_prompt('tech', test_data)
    if prompt:
        print("✅ 科技模板生成成功")
        print(f"生成的提示词长度: {len(prompt)} 字符")
    else:
        print("❌ 科技模板生成失败")

def test_api_endpoints():
    """测试API接口"""
    base_url = "http://localhost:8000"
    
    print("\n🌐 测试API接口...")
    
    try:
        # 测试获取模板列表
        response = requests.get(f"{base_url}/api/prompts")
        if response.status_code == 200:
            result = response.json()
            print(f"✅ 获取模板列表: {result['count']} 个模板")
        else:
            print(f"❌ 获取模板列表失败: {response.status_code}")
        
        # 测试获取特定模板
        response = requests.get(f"{base_url}/api/prompts/tech")
        if response.status_code == 200:
            result = response.json()
            template = result['template']
            print(f"✅ 获取科技模板: {template['name']}")
        else:
            print(f"❌ 获取科技模板失败: {response.status_code}")
        
        # 测试模板生成
        test_data = {
            'title': '测试标题',
            'category': '科技',
            'heat_value': '100万'
        }
        
        response = requests.post(
            f"{base_url}/api/prompts/tech/test",
            json={'test_data': test_data}
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ 测试模板生成成功")
            print(f"提示词长度: {len(result['prompt'])} 字符")
        else:
            print(f"❌ 测试模板生成失败: {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到服务器，请确保服务器正在运行")
    except Exception as e:
        print(f"❌ API测试失败: {e}")

def main():
    """主测试函数"""
    print("=" * 60)
    print("🚀 AI提示词管理系统测试")
    print("=" * 60)
    
    # 测试提示词管理器
    test_prompt_manager()
    
    # 测试API接口
    test_api_endpoints()
    
    print("\n" + "=" * 60)
    print("🎉 测试完成！")
    print("\n💡 使用说明:")
    print("1. 访问 http://localhost:8000")
    print("2. 点击 '提示词管理' 按钮")
    print("3. 在模态框中管理提示词模板")
    print("4. 支持创建、编辑、测试、删除模板")
    print("5. 支持导入/导出配置文件")

if __name__ == "__main__":
    main()