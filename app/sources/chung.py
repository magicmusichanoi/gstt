"""Hàm dùng chung cho các bộ nối."""
import html
import re


def chu(s):
    """HTML -> chữ, giữ ngắt đoạn."""
    s = re.sub(r'<(script|style)\b.*?</\1>', ' ', s, flags=re.S | re.I)
    s = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'</(p|div|tr|li|h\d)>|<br ?/?>', '\n', s, flags=re.I)))
    s = re.sub(r'[ \t\r\xa0]+', ' ', s)
    return re.sub(r'\s*\n\s*', '\n', s).strip()


HO = 'Nguyễn|Trần|Lê|Phạm|Hoàng|Huỳnh|Phan|Vũ|Võ|Đặng|Bùi|Đỗ|Hồ|Ngô|Dương|Lý|Đinh|Đoàn|Đào|Trịnh|Trương|Mai|Lương|Lưu|Tạ|Cao|Hà|Phùng|Tô|Vương|Châu|Chu|Quách|Thái|Tăng|Lâm|Kiều|Khuất|Nghiêm|Triệu|Doãn|Thân|Lã|Ninh|Tống|Đàm|Đậu|Hứa|Mạc|Bạch|Cù|Diệp|Nhữ|Phí|Thạch|Tiêu|Bế|Nông|Hầu|Lục|Thiều|Mẫn|Bành|Âu|Hàn|Ngụy|Biện|Chử|Khổng|Liễu|Nhan|Ôn|Tào|Uông'
W = r'[A-ZÀ-ỸĐ][a-zà-ỹđA-ZÀ-ỸĐ]*'
TEN = re.compile(rf'(?<![\w])(?:{HO}|{HO.upper()})(?: {W}){{1,4}}(?![\w])')
DIA_DANH = re.compile(r'(?i)^(hà (nội|tĩnh|giang|nam|đông|tiên)|hồ chí minh|thái (nguyên|bình|lan)|cao (bằng|lãnh)|lâm đồng|ninh (bình|thuận)|lý thường kiệt|châu (á|âu|đốc|thành))\b')
TO_CHUC = re.compile(r'(?i)(công ty|cty|ctcp|tnhh|ngân hàng|tập đoàn|quỹ|fund|limited|ltd|corp|inc\b|bank|securities|capital|sở giao dịch|ủy ban|tổng công ty)')
NGU_CANH = re.compile(r'(?i)(người nội bộ|cổ đông lớn|có liên quan đến|đã mua|đã bán|đăng ký mua|đăng ký bán|đối với (ông|bà)|\b(ông|bà) [A-ZÀ-ỸĐ]|\bcá nhân\b)')
VAI = re.compile(r'(?i)(người|cổ đông|thành viên|ủy viên|chủ tịch|giám đốc|kế toán|kiểm soát|đã |đăng ký|báo cáo|thông báo|nghị quyết|CP\b|cổ phiếu|trưởng|phó|công bố|quyết định)')
CHE = '[tên cá nhân]'


def co_ca_nhan(t):
    return bool(NGU_CANH.search(t) or any(not _to_chuc(t, m) for m in TEN.finditer(t)))


def _to_chuc(t, m):
    return bool(DIA_DANH.match(m[0]) or TO_CHUC.search(t[max(0, m.start() - 45):m.start()].split('- ')[-1]))


def che_ten(t):
    """Che tên người. Thà che thừa còn hơn sót; bản gốc chỉ xem qua thao tác có lý do và ghi nhật ký."""
    if NGU_CANH.search(t):
        # Dạng "Tên - chức vụ - đã mua ...": đoạn không có từ chức vụ hay tổ chức được coi là tên, kể cả tên nước ngoài
        d = re.split(r'( [-–] )', t.split('\n')[0]) if len(t) < 400 else [t]
        if len(d) > 1:
            t = ''.join(x if x in (' - ', ' – ') or VAI.search(x) or TO_CHUC.search(x) or not re.match(rf'\s*{W}(?: {W})+\s*$', x) else CHE for x in d)
        t = re.sub(rf'\b([Ôô]ng|[Bb]à) {W}(?: {W}){{0,5}}', rf'\1 {CHE}', t)
        t = re.sub(r'(?i)(địa chỉ|nơi ở|thường trú|cccd|cmnd|số định danh)[^);\n]*', r'\1 [đã che]', t)
    return TEN.sub(lambda m: m[0] if _to_chuc(m.string, m) else CHE, t)


def ngay(s):
    d, m, y = s.split('/')
    return f'{y}-{int(m):02d}-{int(d):02d}'
