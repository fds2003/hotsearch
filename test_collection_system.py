#!/usr/bin/env python3
"""
测试新的采集管理系统
"""
import asyncio
import requests
import json
from pprint import pprint

def test_collection_apis():
    """测试采集管理API接口"""
    base_url = "http://localhost:8000"
    
    print("🧪 测试采集管理系统API...")
    
    try:
        # 1. 测试获取系统状态
        print("\n📊 测试系统状态接口...")
        response = requests.get(f"{base_url}/api/collection/status")
        if response.status_code == 200:
            result = response.json()
            print("✅ 系统状态获取成功")
            print(f"   调度器运行: {result['data']['is_running']}")
            print(f"   采集模式: {result['data']['collection_mode']}")
            print(f"   启用平台: {len(result['data']['enabled_platforms'])} 个")
            print(f"   当前间隔: {result['data']['current_interval']} 分钟")
        else:
            print(f"❌ 系统状态获取失败: {response.status_code}")
        
        # 2. 测试获取采集统计
        print("\n📈 测试采集统计接口...")
        response = requests.get(f"{base_url}/api/collection/stats")
        if response.status_code == 200:
            result = response.json()
            stats = result['stats']
            print("✅ 采集统计获取成功")
            print(f"   总采集次数: {stats['total_collections']}")
            print(f"   成功采集: {stats['successful_collections']}")
            print(f"   成功率: {stats['success_rate']}%")
            print(f"   总数据量: {stats['total_items_collected']}")
        else:
            print(f"❌ 采集统计获取失败: {response.status_code}")
        
        # 3. 测试获取配置信息
        print("\n⚙️ 测试配置信息接口...")
        response = requests.get(f"{base_url}/api/collection/config")
        if response.status_code == 200:
            result = response.json()
            config = result['config']
            print("✅ 配置信息获取成功")
            print(f"   采集模式: {config['collection_mode']}")
            print(f"   自动采集: {'启用' if config['auto_collection']['enabled'] else '禁用'}")
            print(f"   快速间隔: {config['auto_collection']['intervals']['quick_scrape']} 分钟")
            print(f"   内容生成: {'启用' if config['content_generation']['auto_generate'] else '禁用'}")
        else:
            print(f"❌ 配置信息获取失败: {response.status_code}")
        
        # 4. 测试获取平台列表
        print("\n🌐 测试平台列表接口...")
        response = requests.get(f"{base_url}/api/collection/platforms")
        if response.status_code == 200:
            result = response.json()
            platforms = result['platforms']
            print("✅ 平台列表获取成功")
            print(f"   总平台数: {len(platforms)} 个")
            print(f"   启用平台: {result['enabled_count']} 个")
            
            print("\n   平台详情:")
            for platform, config in platforms.items():
                status = "✅" if config['enabled'] else "❌"
                print(f"     {status} {config['name']}: 优先级{config['priority']}, 最大{config['max_items']}条")
        else:
            print(f"❌ 平台列表获取失败: {response.status_code}")
        
        # 5. 测试手动采集功能
        print("\n🚀 测试手动采集接口...")
        test_platforms = ["weibo", "baidu"]  # 只测试两个平台，避免过多请求
        response = requests.post(
            f"{base_url}/api/collection/manual",
            json={"platforms": test_platforms}
        )
        if response.status_code == 200:
            result = response.json()
            print("✅ 手动采集触发成功")
            print(f"   消息: {result['message']}")
            print(f"   目标平台: {result['platforms']}")
        else:
            print(f"❌ 手动采集触发失败: {response.status_code}")
        
        # 6. 测试配置验证
        print("\n✅ 测试配置验证接口...")
        test_config = {
            "config": {
                "collection_mode": "auto",
                "auto_collection": {
                    "enabled": True,
                    "intervals": {
                        "quick_scrape": 5,
                        "full_scrape": 30
                    }
                }
            }
        }
        response = requests.post(
            f"{base_url}/api/collection/validate",
            json=test_config
        )
        if response.status_code == 200:
            result = response.json()
            validation = result['validation']
            print("✅ 配置验证成功")
            print(f"   验证结果: {'通过' if result['is_valid'] else '失败'}")
            if validation['errors']:
                print(f"   错误: {validation['errors']}")
            if validation['warnings']:
                print(f"   警告: {validation['warnings']}")
        else:
            print(f"❌ 配置验证失败: {response.status_code}")
        
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到服务器，请确保服务器正在运行在端口8000")
    except Exception as e:
        print(f"❌ 测试过程中出现错误: {e}")

def test_system_functionality():
    """测试系统整体功能"""
    print("\n🔧 系统功能测试...")
    
    # 测试基本数据库连接
    try:
        response = requests.get("http://localhost:8000/api/stats")
        if response.status_code == 200:
            result = response.json()
            print("✅ 基础API工作正常")
            print(f"   热搜总数: {result.get('total', 0)}")
        else:
            print(f"❌ 基础API异常: {response.status_code}")
    except Exception as e:
        print(f"❌ 基础API测试失败: {e}")

def main():
    """主测试函数"""
    print("=" * 60)
    print("🚀 AI采集管理系统测试")
    print("=" * 60)
    
    # 测试基础功能
    test_system_functionality()
    
    # 测试新的采集管理功能
    test_collection_apis()
    
    print("\n" + "=" * 60)
    print("🎉 测试完成！")
    print("\n💡 功能说明:")
    print("1. 📊 状态监控: 实时查看采集系统运行状态")
    print("2. ⚙️ 配置管理: 动态调整采集参数和模式")
    print("3. 🌐 平台管理: 灵活控制各平台的采集开关")
    print("4. 🚀 手动采集: 支持按需触发指定平台采集")
    print("5. 🤖 智能模式: 自动/手动/混合模式切换")
    print("6. 📈 数据统计: 完整的采集成功率和性能监控")

if __name__ == "__main__":
    main()