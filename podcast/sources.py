"""Danh sách nguồn báo. weight cao hơn = ưu tiên hơn khi chọn tin (báo chính luận)."""

SOURCES = [
    # --- Báo chính luận / cơ quan ngôn luận chính thống ---
    {"name": "Nhân Dân", "home": "https://nhandan.vn/", "weight": 3,
     "rss": ["https://nhandan.vn/rss/home.rss", "https://nhandan.vn/rss/chinhtri-1171.rss"]},
    {"name": "Báo Chính phủ", "home": "https://baochinhphu.vn/", "weight": 3,
     "rss": ["https://baochinhphu.vn/home.rss", "https://baochinhphu.vn/rss/home.rss"]},
    {"name": "Quân đội Nhân dân", "home": "https://www.qdnd.vn/", "weight": 2,
     "rss": ["https://www.qdnd.vn/rss/cate/tin-tuc-moi-nhat.rss"]},
    {"name": "Công an Nhân dân", "home": "https://cand.com.vn/", "weight": 2,
     "rss": ["https://cand.com.vn/rss/trang-chu/"]},
    {"name": "VietnamPlus (TTXVN)", "home": "https://www.vietnamplus.vn/", "weight": 2,
     "rss": ["https://www.vietnamplus.vn/rss/home.rss"]},
    {"name": "VTV", "home": "https://vtv.vn/", "weight": 2,
     "rss": ["https://vtv.vn/trang-chu.rss"]},
    # --- Các báo lớn khác ---
    {"name": "VnExpress", "home": "https://vnexpress.net/", "weight": 1,
     "rss": ["https://vnexpress.net/rss/thoi-su.rss", "https://vnexpress.net/rss/the-gioi.rss",
             "https://vnexpress.net/rss/kinh-doanh.rss"]},
    {"name": "Tuổi Trẻ", "home": "https://tuoitre.vn/", "weight": 1,
     "rss": ["https://tuoitre.vn/rss/thoi-su.rss", "https://tuoitre.vn/rss/the-gioi.rss",
             "https://tuoitre.vn/rss/kinh-doanh.rss"]},
    {"name": "Thanh Niên", "home": "https://thanhnien.vn/", "weight": 1,
     "rss": ["https://thanhnien.vn/rss/thoi-su.rss", "https://thanhnien.vn/rss/the-gioi.rss"]},
    {"name": "Dân Trí", "home": "https://dantri.com.vn/", "weight": 1,
     "rss": ["https://dantri.com.vn/rss/xa-hoi.rss", "https://dantri.com.vn/rss/the-gioi.rss"]},
]
