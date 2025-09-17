import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
import pandas as pd
import re
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)

class HotSearchClassifier:
    def __init__(self):
        self.categories = {
            '娱乐': ['明星', '电影', '电视剧', '综艺', '音乐', '演唱会', '粉丝', '爱豆', '偶像'],
            '科技': ['AI', '人工智能', '手机', '苹果', '华为', '小米', '科技', '互联网', '芯片', 'iPhone'],
            '体育': ['足球', '篮球', '奥运', '世界杯', '比赛', '运动员', '体育', '球员'],
            '社会': ['新闻', '事件', '社会', '民生', '政策', '法律', '案件'],
            '财经': ['股票', '基金', '投资', '经济', '金融', '银行', '理财', '创业'],
            '健康': ['健康', '医疗', '疫情', '病毒', '药物', '养生', '运动', '减肥'],
            '教育': ['高考', '考试', '学习', '教育', '学校', '大学', '考研'],
            '游戏': ['游戏', '电竞', '王者荣耀', '英雄联盟', '游戏主播'],
            '美食': ['美食', '菜谱', '餐厅', '小吃', '烹饪'],
            '时尚': ['时尚', '美妆', '穿搭', '护肤', '化妆品', '潮流'],
            '旅游': ['旅游', '景点', '酒店', '出行', '度假'],
            '其他': []
        }
        
        # 构建关键词分类器
        self.keyword_classifier = self._build_keyword_classifier()
    
    def _build_keyword_classifier(self):
        """构建基于关键词的分类器"""
        classifier = {}
        for category, keywords in self.categories.items():
            for keyword in keywords:
                classifier[keyword.lower()] = category
        return classifier
    
    def extract_keywords(self, text: str) -> List[str]:
        """提取关键词"""
        # 清理文本
        text = re.sub(r'[^\w\s]', '', text)
        
        # 使用jieba分词
        words = jieba.lcut(text)
        
        # 过滤停用词和短词
        stopwords = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这'}
        keywords = [word for word in words if len(word) > 1 and word not in stopwords]
        
        return keywords
    
    def classify_by_keywords(self, title: str, description: str = "") -> str:
        """基于关键词的分类"""
        text = (title + " " + description).lower()
        
        category_scores = {}
        for category in self.categories.keys():
            category_scores[category] = 0
        
        # 计算每个分类的得分
        for keyword, category in self.keyword_classifier.items():
            if keyword in text:
                category_scores[category] += 1
        
        # 返回得分最高的分类
        best_category = max(category_scores, key=category_scores.get)
        if category_scores[best_category] == 0:
            return '其他'
        
        return best_category
    
    def classify_by_platform(self, platform: str) -> str:
        """基于平台的默认分类"""
        platform_categories = {
            'weibo': '社会',
            'xiaohongshu': '时尚',
            'zhihu': '科技',
            'douyin': '娱乐',
            'toutiao': '社会',
            'baidu': '社会',      # 百度搜索反映社会关注热点
            'netease': '社会',    # 网易新闻主要是社会新闻
            'sina': '社会',       # 新浪新闻主要是社会新闻
            'bilibili': '娱乐'    # B站主要是娱乐内容
        }
        return platform_categories.get(platform, '其他')
    
    def classify(self, hot_search: Dict) -> Dict:
        """综合分类"""
        title = hot_search.get('title', '')
        description = hot_search.get('description', '')
        platform = hot_search.get('platform', '')
        
        # 基于关键词分类
        keyword_category = self.classify_by_keywords(title, description)
        
        # 如果关键词分类为"其他"，则使用平台默认分类
        if keyword_category == '其他':
            keyword_category = self.classify_by_platform(platform)
        
        # 提取关键词
        keywords = self.extract_keywords(title + " " + description)
        
        # 更新热搜数据
        hot_search['category'] = keyword_category
        hot_search['keywords'] = ','.join(keywords[:10])  # 最多保存10个关键词
        
        return hot_search
    
    def batch_classify(self, hot_searches: List[Dict]) -> List[Dict]:
        """批量分类"""
        classified_searches = []
        
        for hot_search in hot_searches:
            try:
                classified_search = self.classify(hot_search)
                classified_searches.append(classified_search)
            except Exception as e:
                logger.error(f"分类失败: {e}")
                # 保留原数据，使用默认分类
                hot_search['category'] = '其他'
                hot_search['keywords'] = ''
                classified_searches.append(hot_search)
        
        return classified_searches
    
    def get_category_stats(self, hot_searches: List[Dict]) -> Dict[str, int]:
        """获取分类统计"""
        stats = {}
        for hot_search in hot_searches:
            category = hot_search.get('category', '其他')
            stats[category] = stats.get(category, 0) + 1
        
        return stats