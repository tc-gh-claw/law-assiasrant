# 澳門法律問答系統

一個基於網頁嘅澳門法律問答系統，可以搜尋澳門特區公報嘅法律條文並提供分析。

## 功能
- 自然語言輸入法律問題
- 自動搜尋相關法律條文
- 提供簡短摘要同詳細分析

## 安裝

```bash
pip install -r requirements.txt
```

## 運行

```bash
python app.py
```

然後開瀏覽器去 http://localhost:5000

## 技術
- Flask - Web 框架
- BeautifulSoup - 網頁爬蟲
- OpenAI API - 自然語言處理同分析