import os
import json
import re
from datetime import datetime
from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# 法務局網站
BO_BASE_URL = "https://www.bo.dsaj.gov.mo"
BO_HOME_URL = f"{BO_BASE_URL}/cn/home/"

# 澳門常見法律主題數據庫
LAW_TOPICS = {
    "租": {
        "keywords": ["租", "租賃", "租金", "租客", "房東", "業主", "物業", "不動產"],
        "laws": [
            {"title": "民法典 - 租賃合同", "code": "第1041條至第1062條", "category": "民法"},
            {"title": "民法典 - 房屋租賃", "code": "第1063條至第1073條", "category": "民法"},
            {"title": "都市不動產租賃制度", "code": "第10/2011號法律", "category": "特別法"}
        ]
    },
    "勞動": {
        "keywords": ["勞動", "勞工", "僱員", "僱主", "工資", "薪金", "解僱", "辭職", "假期", "工時"],
        "laws": [
            {"title": "勞動關係法", "code": "第21/2009號法律", "category": "勞動法"},
            {"title": "勞動訴訟法典", "code": "第9/2003號法律", "category": "程序法"},
            {"title": "最低工資", "code": "第5/2020號法律", "category": "勞動法"}
        ]
    },
    "合同": {
        "keywords": ["合同", "合約", "協議", "違約", "解除", "終止", "義務", "權利"],
        "laws": [
            {"title": "民法典 - 債權總論", "code": "第391條至第534條", "category": "民法"},
            {"title": "民法典 - 各種合同", "code": "第915條至第1103條", "category": "民法"},
            {"title": "消費者權益保護法", "code": "第9/93/M號法律", "category": "消費者保護"}
        ]
    },
    "公司": {
        "keywords": ["公司", "商業", "商號", "股東", "董事", "註冊", "登記", "營業"],
        "laws": [
            {"title": "商法典", "code": "第40/99/M號法令", "category": "商法"},
            {"title": "商業登記法典", "code": "第56/95/M號法令", "category": "程序法"},
            {"title": "公司法", "code": "第6/99/M號法律", "category": "商法"}
        ]
    },
    "稅務": {
        "keywords": ["稅", "稅務", "稅收", "所得稅", "營業稅", "印花稅", "申報", "納稅"],
        "laws": [
            {"title": "職業稅章程", "code": "第2/78/M號法律", "category": "稅法"},
            {"title": "所得補充稅章程", "code": "第21/78/M號法律", "category": "稅法"},
            {"title": "營業稅章程", "code": "第15/77/M號法律", "category": "稅法"},
            {"title": "印花稅章程", "code": "第17/88/M號法律", "category": "稅法"}
        ]
    },
    "刑事": {
        "keywords": ["刑事", "犯罪", "刑法", "盜竊", "詐騙", "傷人", "毒品", "逮捕", "拘留"],
        "laws": [
            {"title": "刑法典", "code": "第58/95/M號法令", "category": "刑法"},
            {"title": "刑事訴訟法典", "code": "第17/96/M號法令", "category": "程序法"},
            {"title": "預防及遏制清洗黑錢犯罪", "code": "第2/2006號法律", "category": "特別刑法"}
        ]
    },
    "婚姻": {
        "keywords": ["婚姻", "結婚", "離婚", "夫妻", "配偶", "贍養", "撫養", "子女"],
        "laws": [
            {"title": "民法典 - 婚姻法", "code": "第1471條至第1628條", "category": "民法"},
            {"title": "民法典 - 親子關係", "code": "第1629條至第1783條", "category": "民法"}
        ]
    },
    "繼承": {
        "keywords": ["繼承", "遺產", "遺囑", "繼承人", "被繼承人", "遺贈"],
        "laws": [
            {"title": "民法典 - 繼承法", "code": "第1784條至第2027條", "category": "民法"}
        ]
    },
    "交通": {
        "keywords": ["交通", "駕駛", "車輛", "酒駕", "超速", "牌照", "違例", "道路"],
        "laws": [
            {"title": "道路交通法", "code": "第3/2007號法律", "category": "行政法"},
            {"title": "車輛檢驗規章", "code": "第34/2003號行政法規", "category": "行政法規"}
        ]
    },
    "建築": {
        "keywords": ["建築", "工程", "地盤", "建築師", "承建商", "准照", "樓宇"],
        "laws": [
            {"title": "都市建築法律制度", "code": "第12/2013號法律", "category": "行政法"},
            {"title": "土地法", "code": "第10/2013號法律", "category": "行政法"}
        ]
    }
}

class LawSearcher:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def identify_topic(self, query):
        """識別問題屬於邊個法律主題"""
        query_lower = query.lower()
        matched_topics = []
        
        for topic_key, topic_data in LAW_TOPICS.items():
            score = 0
            for keyword in topic_data["keywords"]:
                if keyword in query_lower:
                    score += 1
            if score > 0:
                matched_topics.append({
                    "topic": topic_key,
                    "score": score,
                    "laws": topic_data["laws"]
                })
        
        # 按相關度排序
        matched_topics.sort(key=lambda x: x["score"], reverse=True)
        return matched_topics
    
    def get_recent_bulletins(self, limit=10):
        """獲取最近嘅公報列表"""
        try:
            response = self.session.get(BO_HOME_URL, timeout=30)
            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')
            
            bulletins = []
            links = soup.find_all('a', href=re.compile(r'/cn/bo/'))
            
            for link in links[:limit]:
                title = link.get_text(strip=True)
                href = link.get('href')
                if href and title and '公報' in title:
                    if not href.startswith('http'):
                        href = BO_BASE_URL + href
                    bulletins.append({
                        'title': title,
                        'url': href
                    })
            
            return bulletins
        except Exception as e:
            print(f"Error fetching bulletins: {e}")
            return []
    
    def search_laws(self, query, max_results=5):
        """搜尋相關法律條文"""
        # 識別主題
        matched_topics = self.identify_topic(query)
        
        results = []
        
        # 加入主題相關法律
        for topic in matched_topics[:2]:  # 最多取兩個主題
            for law in topic["laws"]:
                results.append({
                    'title': law['title'],
                    'code': law['code'],
                    'category': law['category'],
                    'content': f"{law['title']} ({law['code']}) - {law['category']}",
                    'source': '澳門法律數據庫',
                    'url': BO_HOME_URL,
                    'relevance': topic['score']
                })
        
        # 加入最近公報
        bulletins = self.get_recent_bulletins(limit=5)
        for bulletin in bulletins:
            # 檢查公報標題是否同問題相關
            relevance = self._check_relevance(bulletin['title'], query)
            if relevance > 0:
                results.append({
                    'title': bulletin['title'],
                    'code': '',
                    'category': '最新公報',
                    'content': f"最新公報：{bulletin['title']}",
                    'source': '澳門特區公報',
                    'url': bulletin['url'],
                    'relevance': relevance
                })
        
        # 按相關度排序並限制數量
        results.sort(key=lambda x: x.get('relevance', 0), reverse=True)
        return results[:max_results]
    
    def _check_relevance(self, text, query):
        """檢查文本同問題嘅相關度"""
        text_lower = text.lower()
        query_lower = query.lower()
        
        # 提取問題關鍵字
        keywords = self._extract_keywords(query_lower)
        
        score = 0
        for keyword in keywords:
            if keyword in text_lower:
                score += 1
        
        return score
    
    def _extract_keywords(self, query):
        """提取關鍵字"""
        # 停用詞
        stop_words = ['我', '想', '知', '問', '請問', '係', '咩', '點', '樣', '有', '冇', '的', '是', '什麼', '如何', '可以']
        
        # 簡單分詞
        words = []
        for i in range(len(query)):
            for j in range(i+1, min(i+6, len(query)+1)):
                word = query[i:j]
                if len(word) >= 2 and word not in stop_words:
                    words.append(word)
        
        return list(set(words))

class LawAnalyzer:
    """法律分析器"""
    
    def analyze(self, question, laws):
        """分析法律問題並生成答案"""
        
        # 簡短摘要
        summary = self.generate_summary(question, laws)
        
        # 詳細分析
        analysis = self.generate_analysis(question, laws)
        
        return {
            'summary': summary,
            'analysis': analysis
        }
    
    def generate_summary(self, question, laws):
        """生成簡短摘要"""
        if not laws:
            return "根據你嘅問題，我暫時搵唔到直接對應嘅法律條文。建議查詢專業法律意見或聯絡法務局。"
        
        # 識別主要法律領域
        categories = list(set([law.get('category', '其他') for law in laws]))
        
        summary = f"你嘅問題涉及**{'、'.join(categories)}**領域。"
        
        if len(laws) > 0:
            main_law = laws[0]
            summary += f"主要相關法律係《{main_law['title']}》"
            if main_law.get('code'):
                summary += f"（{main_law['code']}）"
            summary += "。詳細分析請見下文。"
        
        return summary
    
    def generate_analysis(self, question, laws):
        """生成詳細分析"""
        
        analysis = f"""## 問題分析

**你嘅問題：** {question}

---

"""
        
        if laws:
            analysis += "## 相關法律條文\n\n"
            
            for i, law in enumerate(laws, 1):
                analysis += f"""### {i}. {law['title']}
"""
                if law.get('code'):
                    analysis += f"- **法條編號：** {law['code']}\n"
                analysis += f"- **類別：** {law.get('category', '未分類')}\n"
                if law.get('url') and law['url'] != BO_HOME_URL:
                    analysis += f"- **全文連結：** {law['url']}\n"
                analysis += f"- **內容摘要：** {law.get('content', '請參閱原文')}\n\n"
            
            analysis += """---

## 一般性說明

根據上述法律條文，呢類問題通常涉及以下幾個方面：

1. **權利義務關係** - 各方當事人嘅法律地位
2. **程序要求** - 需要履行嘅手續同程序
3. **法律後果** - 違反規定可能面臨嘅責任

---

"""
        else:
            analysis += """## 搜尋結果

暫時未能喺法律數據庫搵到同你問題直接對應嘅條文。可能原因：

1. 問題比較具體，需要更具體嘅法律檔案
2. 涉及較新嘅法律修訂，未完全收錄
3. 可能需要查閱司法判例或行政指引

---

"""
        
        analysis += """## 建議下一步

1. **查閱原文** - 點擊上面連結睇完整法律條文
2. **諮詢專業人士** - 聯絡律師或法律顧問獲取針對性意見
3. **聯絡政府部門** - 相關部門可以提供官方解釋

---

## ⚠️ 重要聲明

**本系統提供嘅資訊只供參考，唔構成正式法律意見。**

- 法律條文可能已經修訂，請以澳門特區公報最新版本為準
- 具體案件需要考慮所有相關事實同法律
- 如需準確法律建議，請諮詢註冊律師

---

*資料來源：澳門特別行政區法務局《特區公報》*
*系統開發：蝦仔 ❤️‍🔥*
"""
        
        return analysis

# 初始化
searcher = LawSearcher()
analyzer = LawAnalyzer()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/search', methods=['POST'])
def search():
    try:
        data = request.get_json()
        question = data.get('question', '').strip()
        
        if not question:
            return jsonify({'error': '請輸入問題'}), 400
        
        # 搜尋相關法律
        laws = searcher.search_laws(question)
        
        # 分析問題
        analysis_result = analyzer.analyze(question, laws)
        
        return jsonify({
            'summary': analysis_result['summary'],
            'analysis': analysis_result['analysis'],
            'laws': laws
        })
        
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500

@app.route('/api/topics', methods=['GET'])
def get_topics():
    """獲取支援嘅法律主題"""
    topics = []
    for key, data in LAW_TOPICS.items():
        topics.append({
            'id': key,
            'keywords': data['keywords'][:5],  # 只顯示前5個關鍵字
            'law_count': len(data['laws'])
        })
    return jsonify(topics)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)