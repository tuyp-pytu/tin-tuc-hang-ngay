"""Danh sách nguồn báo.

weight: trọng số ưu tiên (báo chính luận cao hơn).
spoken: tên báo khi đọc ("Theo ...").
rss: danh sách (url, mục). Mục: "vn" = trong nước, "world" = thế giới, None = lẫn lộn (tự phân loại).
"""

SOURCES = [
    # --- Báo chính luận / cơ quan ngôn luận chính thống ---
    {"name": "Nhân Dân", "spoken": "báo Nhân Dân", "home": "https://nhandan.vn/", "weight": 3,
     "rss": [("https://nhandan.vn/rss/home.rss", None), ("https://nhandan.vn/rss/chinhtri-1171.rss", "vn"),
             ("https://nhandan.vn/rss/thegioi-1231.rss", "world")]},
    {"name": "Báo Chính phủ", "spoken": "Báo điện tử Chính phủ", "home": "https://baochinhphu.vn/", "weight": 3,
     "rss": [("https://baochinhphu.vn/home.rss", "vn")]},
    {"name": "Quân đội Nhân dân", "spoken": "báo Quân đội Nhân dân", "home": "https://www.qdnd.vn/", "weight": 2,
     "rss": [("https://www.qdnd.vn/rss/cate/tin-tuc-moi-nhat.rss", None)]},
    {"name": "Công an Nhân dân", "spoken": "báo Công an Nhân dân", "home": "https://cand.com.vn/", "weight": 2,
     "rss": [("https://cand.com.vn/rss/trang-chu/", None)]},
    {"name": "VietnamPlus (TTXVN)", "spoken": "Thông tấn xã Việt Nam", "home": "https://www.vietnamplus.vn/", "weight": 2,
     "rss": [("https://www.vietnamplus.vn/rss/home.rss", None)]},
    {"name": "VTV", "spoken": "Đài Truyền hình Việt Nam", "home": "https://vtv.vn/", "weight": 2,
     "rss": [("https://vtv.vn/rss/chinh-tri.rss", "vn"), ("https://vtv.vn/rss/the-gioi.rss", "world")]},
    # --- Các báo lớn khác ---
    {"name": "VnExpress", "spoken": "báo VnExpress", "home": "https://vnexpress.net/", "weight": 1,
     "rss": [("https://vnexpress.net/rss/thoi-su.rss", "vn"), ("https://vnexpress.net/rss/the-gioi.rss", "world")]},
    {"name": "Tuổi Trẻ", "spoken": "báo Tuổi Trẻ", "home": "https://tuoitre.vn/", "weight": 1,
     "rss": [("https://tuoitre.vn/rss/thoi-su.rss", "vn"), ("https://tuoitre.vn/rss/the-gioi.rss", "world")]},
    {"name": "Thanh Niên", "spoken": "báo Thanh Niên", "home": "https://thanhnien.vn/", "weight": 1,
     "rss": [("https://thanhnien.vn/rss/thoi-su.rss", "vn"), ("https://thanhnien.vn/rss/the-gioi.rss", "world")]},
    {"name": "Dân Trí", "spoken": "báo Dân Trí", "home": "https://dantri.com.vn/", "weight": 1,
     "rss": [("https://dantri.com.vn/rss/thoi-su.rss", "vn"), ("https://dantri.com.vn/rss/the-gioi.rss", "world")]},
]
