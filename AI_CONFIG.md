# AI内容生成配置指南

## 概述

热搜爬虫系统已集成AI大模型功能，可以为热搜话题生成适合数字人播报的口述内容。即使没有配置AI API密钥，系统也会使用内置的智能模板生成高质量内容。

## 支持的AI模型

系统支持以下AI模型，按优先级排序：

### 1. 智谱AI GLM-4 (推荐)
- **优势**: 中文表现优秀，免费额度较多
- **申请地址**: https://open.bigmodel.cn/
- **配置方法**:
  ```python
  # 在 ai_content_generator.py 中修改
  'zhipu': {
      'headers': {'Authorization': 'Bearer YOUR_ZHIPU_API_KEY'},
      'model': 'glm-4'
  }
  ```

### 2. OpenAI GPT-3.5-turbo
- **优势**: 稳定可靠，内容质量高
- **申请地址**: https://platform.openai.com/
- **配置方法**:
  ```python
  # 在 ai_content_generator.py 中修改
  'openai': {
      'headers': {'Authorization': 'Bearer YOUR_OPENAI_API_KEY'},
      'model': 'gpt-3.5-turbo'
  }
  ```

### 3. 阿里通义千问
- **优势**: 国产模型，响应速度快
- **申请地址**: https://dashscope.aliyuncs.com/
- **配置方法**:
  ```python
  # 在 ai_content_generator.py 中修改
  'tongyi': {
      'headers': {'Authorization': 'Bearer YOUR_TONGYI_API_KEY'},
      'model': 'qwen-turbo'
  }
  ```

### 4. Claude (Anthropic)
- **优势**: 安全性高，逻辑性强
- **申请地址**: https://console.anthropic.com/
- **配置方法**:
  ```python
  # 在 ai_content_generator.py 中修改
  'claude': {
      'headers': {
          'x-api-key': 'YOUR_CLAUDE_API_KEY',
          'anthropic-version': '2023-06-01'
      },
      'model': 'claude-3-haiku-20240307'
  }
  ```

## 配置步骤

1. **获取API密钥**
   - 访问对应AI服务商网站
   - 注册账户并申请API密钥
   - 充值或获取免费额度

2. **修改配置文件**
   ```bash
   # 编辑配置文件
   nano ai_content_generator.py
   
   # 找到对应的API配置，替换YOUR_*_API_KEY
   ```

3. **重启服务**
   ```bash
   # 重启服务以加载新配置
   python run.py server
   ```

## 内容模板说明

系统根据不同热搜分类使用不同的生成策略：

| 分类 | 风格特点 | 示例 |
|------|----------|------|
| 娱乐 | 轻松活泼，富有感染力 | "娱乐圈又有新动态啦！..." |
| 科技 | 专业严谨，通俗易懂 | "科技前沿资讯：..." |
| 体育 | 激情饱满，现场感强 | "体育热点快报：..." |
| 社会 | 客观中性，信息准确 | "今日热搜话题：..." |
| 其他 | 自然流畅，适应性强 | "最新资讯：..." |

## 备用内容机制

**即使未配置AI API，系统也能正常工作！**

- ✅ 智能模板：根据分类和平台生成适配内容
- ✅ 多样化表达：随机选择不同表达风格
- ✅ 平台适配：针对不同平台调整语气
- ✅ 关键词提取：自动提取话题关键信息

## 使用方法

### Web界面操作

1. **批量生成**
   - 访问 http://localhost:8000
   - 点击右上角"生成AI内容"按钮
   - 系统自动为所有未生成内容的热搜生成口述文本

2. **单个生成**
   - 在热搜列表中点击"生成内容"按钮
   - 立即为该条热搜生成AI内容

3. **查看和使用**
   - 点击"查看AI内容"展开生成的内容
   - 使用"复制内容"功能复制到剪贴板
   - 使用"试听"功能进行语音播报测试

### API调用

1. **批量生成API**
   ```bash
   curl -X POST "http://localhost:8000/api/generate_content" \
        -H "Content-Type: application/json"
   ```

2. **获取单个内容**
   ```bash
   curl "http://localhost:8000/api/spoken_content/123"
   ```

## 数字人集成建议

### 1. 内容获取
```python
import requests

# 获取热搜列表和AI内容
response = requests.get('http://localhost:8000/api/hot_searches?limit=10')
hot_searches = response.json()['data']

for item in hot_searches:
    if item['ai_spoken_content']:
        # 使用生成的口述内容
        digital_human_speak(item['ai_spoken_content'])
```

### 2. 语音合成参数建议
- **语速**: 0.8-1.0 (适中偏慢，便于理解)
- **音调**: 1.0-1.2 (自然亲和)
- **停顿**: 句号后停顿1-2秒
- **语言**: zh-CN (中文普通话)

### 3. 播报时机
- 整点新闻播报
- 热搜更新推送
- 用户主动询问
- 定时资讯播报

## 质量优化建议

### 1. 内容筛选
- 优先播报热度高的话题
- 过滤敏感或不适宜内容
- 根据用户偏好定制分类

### 2. 个性化定制
- 调整语气风格（正式/轻松）
- 自定义内容长度
- 添加个性化开场白

### 3. 实时更新
- 定时抓取最新热搜
- 自动生成新内容
- 删除过时话题

## 故障排除

### 常见问题

1. **API调用失败**
   - 检查网络连接
   - 验证API密钥正确性
   - 确认账户余额充足

2. **内容质量不佳**
   - 尝试更换AI模型
   - 调整提示词模板
   - 检查输入数据质量

3. **生成速度慢**
   - 启用并发生成
   - 使用更快的模型
   - 减少单次生成数量

### 日志查看
```bash
# 查看系统日志
tail -f logs/app.log

# 查看AI生成日志
grep "ai_content_generator" logs/app.log
```

## 技术特性

- ✅ **多模型支持**: 同时支持4种主流AI模型
- ✅ **自动降级**: API失败时自动使用备用模板  
- ✅ **并发生成**: 支持批量并发处理
- ✅ **分类适配**: 根据内容分类使用不同风格
- ✅ **平台感知**: 针对不同平台调整表达方式
- ✅ **缓存机制**: 避免重复生成相同内容
- ✅ **错误处理**: 完善的异常处理和重试机制

## 成本估算

以智谱AI为例（免费额度用完后）：
- 每条内容约消耗100-200 tokens
- 价格约0.001元/1000tokens  
- 每天100条热搜约花费0.01-0.02元
- 月成本约0.3-0.6元

**性价比极高，完全适合个人和小团队使用！**

---

如有问题，请查看系统日志或联系技术支持。