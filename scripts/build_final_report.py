"""Build the group report and the standalone experimental chapter from handed-off benchmark evidence.

Requires python-docx and matplotlib. Run from the repository root.
"""
from collections import defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'results/sprint4/official'
OUT = ROOT / 'report/sprint4/final'
OUT.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(DATA / 'processed/.mpl-cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# Refresh the explicit table-of-contents page numbers after PDF pagination.
if '--index-from-pdf' in __import__('sys').argv:
    import fitz
    index = {}
    for filename, kind in [('Bao_cao_TCP_tong_hop', 'main'), ('S4_04_Nguyet_ket_qua_va_danh_gia', 'standalone')]:
        pdf = fitz.open(OUT / (filename + '.pdf'))
        mapping = {}
        for number, page in enumerate(pdf, 1):
            for line in page.get_text().splitlines():
                line = line.strip()
                if ('……' not in line and (line.startswith(('CHƯƠNG ', 'PHỤ LỤC ')) or line in
                    ['KẾT LUẬN','LỜI MỞ ĐẦU','TÀI LIỆU THAM KHẢO','KẾT QUẢ THỰC NGHIỆM'])):
                    mapping[line] = number
        index[kind] = mapping
    (OUT / 'page-index.json').write_text(json.dumps(index, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Updated page-index.json; rebuild DOCX and export PDF again.')
    raise SystemExit(0)

EXP = json.loads((DATA / 'source/experiment.json').read_text())
PROV = json.loads((DATA / 'processed/provenance.json').read_text())
EXPID = EXP['experiment_id']
COMMIT = EXP['client']['commit_sha']
RAW_SHA = hashlib.sha256((DATA / 'source/raw.csv').read_bytes()).hexdigest()
assert RAW_SHA == PROV['input_sha256']['raw.csv']


def rows(name):
    with (DATA / 'processed' / name).open() as f:
        return list(csv.DictReader(f))


CONFIGS = rows('statistics.csv')
REPS = rows('repetitions.csv')
AGG = rows('aggregate.csv')


def fmt(x, digits=3):
    return f'{float(x):.{digits}f}'.replace('.', ',')


def chart(kind):
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.7))
    plt.rcParams.update({'font.size': 10})
    for ax, direction in zip(axes, ['upload', 'download']):
        if kind == 'clients':
            key, levels, fixed, label = 'num_clients', [1, 5, 10], {'source_size_bytes':50000000,'chunk_size_bytes':262144}, 'Số Client'
        elif kind == 'chunk':
            key, levels, fixed, label = 'chunk_size_bytes', [16384,65536,262144], {'source_size_bytes':50000000,'num_clients':1}, 'Chunk Client (KiB)'
        elif kind == 'size':
            key, levels, fixed, label = 'source_size_bytes', [1000000,10000000,50000000], {'chunk_size_bytes':262144,'num_clients':1}, 'File (MB thập phân)'
        else:
            # Compare aggregate and per-client in separate panels, without conflating windows.
            items = sorted([r for r in AGG if int(r['source_size_bytes'])==50000000 and int(r['chunk_size_bytes'])==262144], key=lambda r:int(r['num_clients']))
            values = [float(r['mean_mbps']) for r in items] if direction=='upload' else [float(r['makespan_mean_s']) for r in items]
            errors = [float(r['std_mbps']) for r in items] if direction=='upload' else [float(r['makespan_std_s']) for r in items]
            ax.errorbar([0,1,2], values, yerr=errors, marker='o', capsize=4)
            ax.set_xticks([0,1,2], ['1','5','10']); ax.set_xlabel('Số Client')
            ax.set_title('Combined goodput' if direction=='upload' else 'Full repetition makespan')
            ax.set_ylabel('Mbps' if direction=='upload' else 'Giây');ax.grid(alpha=.25)
            continue
        means, errors = [], []
        for level in levels:
            subset = [r for r in REPS if r['direction']==direction and int(r[key])==level and all(int(r[k])==v for k,v in fixed.items())]
            vals = [float(r['mean_mbps']) for r in subset]
            assert len(vals)==5
            means.append(statistics.mean(vals));errors.append(statistics.stdev(vals))
        labels = [str(v//1024 if kind=='chunk' else v//1000000 if kind=='size' else v) for v in levels]
        ax.errorbar([0,1,2], means, yerr=errors, marker='o', capsize=4, color='#176b9b' if direction=='upload' else '#b65a20')
        ax.set_xticks([0,1,2], labels);ax.set_xlabel(label);ax.set_ylabel('Mbps / Client');ax.set_title(direction.capitalize());ax.grid(alpha=.25)
    fig.tight_layout()
    path=OUT/f'figure-{kind}.png';fig.savefig(path,dpi=200);plt.close(fig)
    return path


FIGS = {kind:chart(kind) for kind in ['clients','chunk','size','aggregate']}


def init():
    d=Document();s=d.sections[0]
    s.page_width=Cm(21);s.page_height=Cm(29.7)
    s.top_margin=s.bottom_margin=Cm(2);s.left_margin=Cm(2.5);s.right_margin=Cm(2)
    for name in ['Normal','Body Text','List Bullet','List Number','Caption']:
        st=d.styles[name];st.font.name='Times New Roman';st.font.size=Pt(13)
        st._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Times New Roman')
        st.paragraph_format.line_spacing=1.15;st.paragraph_format.space_after=Pt(5)
    for name, size in [('Title',20),('Subtitle',13),('Heading 1',16),('Heading 2',14),('Heading 3',13)]:
        st=d.styles[name];st.font.name='Times New Roman';st.font.size=Pt(size);st.font.color.rgb=RGBColor(0,0,0)
        st.paragraph_format.keep_with_next=True
    d.styles['Caption'].font.size=Pt(11)
    d.styles['Caption'].font.color.rgb=RGBColor(0,0,0)
    d.styles['Caption'].font.italic=True
    for name in ['TOC 1','TOC 2']:
        if name in d.styles:d.styles[name].font.name='Times New Roman';d.styles[name].font.size=Pt(12)
    foot=s.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
    foot.add_run('Trang ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
    d.core_properties.author='Nhóm thực hiện ET4230';d.core_properties.last_modified_by='Nhóm thực hiện ET4230';d.core_properties.comments=''
    return d


def p(d,text):
    x=d.add_paragraph(text);x.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;return x


def heading(d,title,level=1,newpage=False):
    h=d.add_heading(title,level);h.paragraph_format.page_break_before=newpage;return h


def table(d,title,headers,data):
    cap=d.add_paragraph(title,'Caption');cap.paragraph_format.keep_with_next=True
    t=d.add_table(rows=1,cols=len(headers));t.style='Table Grid'
    for c,s in zip(t.rows[0].cells,headers):c.text=s
    flag=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(flag)
    for values in data:
        for c,v in zip(t.add_row().cells,values):c.text=str(v)
    for i,row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for cell in row.cells:
            for para in cell.paragraphs:
                para.paragraph_format.space_after=Pt(3);para.paragraph_format.space_before=Pt(3);para.paragraph_format.line_spacing=1.0
                for r in para.runs:r.font.name='Times New Roman';r.font.size=Pt(10.5);r.bold=i==0
    d.add_paragraph().paragraph_format.space_after=Pt(0)


def picture(d,kind,caption):
    x=d.add_paragraph();x.paragraph_format.keep_with_next=True
    x.add_run().add_picture(str(FIGS[kind]),width=Cm(16));x.alignment=WD_ALIGN_PARAGRAPH.CENTER
    x=d.add_paragraph(caption,'Caption');x.alignment=WD_ALIGN_PARAGRAPH.CENTER


def front(d,standalone):
    for text,style in [('BÁO CÁO BÀI TẬP LỚN','Title'),('HỌC PHẦN ET4230 — MẠNG MÁY TÍNH','Subtitle'),('CHIA SẺ TỆP CLIENT–SERVER QUA TCP','Title'),('Tin cậy, tính toàn vẹn và đánh giá thực nghiệm','Subtitle')]:
        x=d.add_paragraph(text,style);x.alignment=WD_ALIGN_PARAGRAPH.CENTER
    if standalone:p(d,'PHẦN S4-04 — KẾT QUẢ THỰC NGHIỆM VÀ DIỄN GIẢI THỐNG KÊ')
    else:
        p(d,'Nhóm thực hiện: ..................................................................')
        p(d,'Giảng viên hướng dẫn: .........................................................')
    p(d,'Dữ liệu: benchmark LAN ngày 19/12/2026. Bản trình review; chưa tự xác nhận nghiệm thu.')
    heading(d,'MỤC LỤC',newpage=True)
    headings = (['KẾT QUẢ THỰC NGHIỆM'] if standalone else
                ['LỜI MỞ ĐẦU','CHƯƠNG 1. MỤC TIÊU VÀ CƠ SỞ','CHƯƠNG 2. THIẾT KẾ VÀ TRIỂN KHAI',
                 'CHƯƠNG 3. KIỂM THỬ VÀ PHƯƠNG PHÁP ĐO','CHƯƠNG 4. KẾT QUẢ THỰC NGHIỆM'])
    headings += ['KẾT LUẬN','PHỤ LỤC A. THỐNG KÊ ĐẦY ĐỦ','PHỤ LỤC B. TÁI LẬP VÀ TRUY VẾT','TÀI LIỆU THAM KHẢO']
    index_file = OUT / 'page-index.json'
    index = json.loads(index_file.read_text()) if index_file.exists() else {}
    pages = index.get('standalone' if standalone else 'main', {})
    for title in headings:
        x=d.add_paragraph(title + '  ……  ' + str(pages.get(title, '—')))
        x.paragraph_format.space_after=Pt(3)
        for run in x.runs:run.font.size=Pt(11)

    settings=d.settings.element;flag=OxmlElement('w:updateFields');flag.set(qn('w:val'),'true');settings.append(flag)


def theory(d):
    heading(d,'CHƯƠNG 1. MỤC TIÊU VÀ CƠ SỞ',newpage=True)
    heading(d,'1.1. Bài toán và phạm vi',2)
    p(d,'Đề tài xây dựng ứng dụng chia sẻ tệp nhị phân giữa Client và Server qua TCP/IPv4, hỗ trợ UPLOAD, DOWNLOAD, LIST và QUIT. Yêu cầu là nhận đủ byte, xác minh SHA-256, giữ tệp đích cũ khi truyền lỗi, phục vụ nhiều kết nối và lưu số đo có thể truy vết. TLS, xác thực/phân quyền, resume và GUI chưa thuộc tính năng đã triển khai.')
    heading(d,'1.2. TCP và ranh giới thông điệp',2)
    p(d,'TCP cung cấp luồng byte tin cậy có thứ tự, không bảo toàn ranh giới thông điệp [1]. Header ứng dụng là JSON UTF-8 kết thúc LF, tối đa 65.536 byte tính cả LF; payload gồm đúng file_size byte nhị phân. Connection giữ dữ liệu đọc dư trong buffer. Một lần sendall không tương ứng một recv hoặc một segment TCP; chunk là giới hạn xử lý ứng dụng, không phải MTU.')
    heading(d,'1.3. Toàn vẹn và tiêu chí hoàn tất',2)
    p(d,'Kích thước kiểm soát số byte, SHA-256 phát hiện sai khác nội dung. Client chỉ ghi SUCCESS khi completion và checksum hợp lệ. SHA-256 không mã hóa, không xác thực người gửi; chưa có TLS nên không bảo vệ trước đối thủ chủ động sửa cả payload và hash. Ghi staging/.part rồi rename tránh công bố tệp dở, không bảo đảm dữ liệu đã fsync bền vững sau mất điện.')
    heading(d,'CHƯƠNG 2. THIẾT KẾ VÀ TRIỂN KHAI',newpage=True)
    heading(d,'2.1. Kiến trúc và trách nhiệm',2)
    table(d,'Bảng 1. Thành phần hệ thống',['Thành phần','Trách nhiệm'],[
        ['Client','CLI, mỗi phiên một socket, truyền theo chunk, kiểm completion/hash, timer và CSV.'],
        ['Server/Storage','Worker theo connection, admission limit, khóa filename theo owner, staging và publish.'],
        ['Common','Framing và buffer, transfer helpers, measurement, CSV, metadata.'],
        ['Runner','Nhiều FileClient/socket độc lập, tổng hợp CSV sau worker; S3 có chunk/repetition/scenario.']])
    heading(d,'2.2. Luồng truyền và xử lý lỗi',2)
    p(d,'Upload: Client prehash nguồn → request filename/size/hash → Server validate và lock/staging → READY → payload → Server kiểm đủ byte/hash, publish và trả SUCCESS → Client verify. Download: request → OK+size → payload → SUCCESS+hash; Client ghi/hash .part và chỉ rename sau xác minh. Timeout, sai hash hoặc mất completion ghi FAILED; không biến lượt lỗi thành thành công bằng retry ẩn.')
    p(d,'Server dùng một worker cho mỗi connection, giới hạn mặc định 10 active Client. Khóa độc quyền theo filename làm cùng tên nhận FILE_BUSY trước READY/OK; khác tên có thể tiến triển đồng thời. Global mutex chỉ giữ ngắn khi cập nhật cấu trúc quản lý; finally giải phóng đúng owner và dọn staging. SERVER_BUSY khác backlog hệ điều hành. Lỗi fatal yêu cầu reconnect; lỗi recoverable như FILE_NOT_FOUND/FILE_BUSY cho phép tiếp tục phiên.')
    heading(d,'CHƯƠNG 3. KIỂM THỬ VÀ PHƯƠNG PHÁP ĐO',newpage=True)
    heading(d,'3.1. Bằng chứng chức năng và benchmark',2)
    p(d,'Test chức năng, smoke và benchmark có mục tiêu khác nhau. Log Linux/Python 3.11.17 ngày 08/12 ghi 230 tests PASS. PR #20 báo Windows/Python 3.11.9 lần đầu 235 passed/1 failed, lần sau 236 passed; giữ cả lần lỗi Server nghi không ổn định. Các kết quả này không được cộng vào n benchmark. Dataset LAN sau đây dùng Python 3.11.18 theo metadata, độc lập với số test chức năng.')
    heading(d,'3.2. Timer, concurrency và logging',2)
    p(d,'Client dùng perf_counter [2]. Sprint 2 có READY gate để chứng minh dispatch/I/O concurrent, làm upload đầu chứa gate wait. Sprint 3 đặt start barrier trước request và không dùng READY gate trong timer. Mỗi worker có Client/socket, tên remote và thư mục download riêng; ghi CSV riêng, parent tổng hợp để tránh race. Run UUID, session/environment UUID và commit giúp truy vết. Metadata SHA là snapshot do vận hành khai báo, chưa phải attestation từ tiến trình Server qua protocol.')


def experiment(d,standalone):
    prefix='' if standalone else '4.'
    heading(d,'KẾT QUẢ THỰC NGHIỆM' if standalone else 'CHƯƠNG 4. KẾT QUẢ THỰC NGHIỆM',newpage=True)
    heading(d,prefix+'1. Thiết bị, dữ liệu và ma trận',2)
    hardware=[]
    for name,key in [('OS','os'),('Python','python_version'),('CPU','cpu'),('Logical CPU','logical_cpu_count'),('RAM bytes','ram_bytes'),('Network','network_type')]:
        hardware.append([name,EXP['client'][key],EXP['server'][key]])
    hardware.append(['IP / port','192.168.1.215 (socket)','192.168.1.115:5000'])
    table(d,'Bảng 2. Thiết bị và metadata thực nghiệm',['Thông số','Laptop Client','PC Server'],hardware)
    p(d,'Hai checkout cùng full SHA '+COMMIT+' và clean tree; Server chunk cố định 65.536 byte. Ma trận 1/5/10 Client × chunk Client 16/64/256 KiB × tệp 1/10/50 MB thập phân, upload và download, R=5. OS được ghi nguyên chuỗi collector, không tự suy thành tên thương mại. Client IP ở experiment là unknown; environment/worker socket ghi 192.168.1.215. Không có model đĩa, RSSI/AP/channel/link speed hoặc cache-reset log.')
    p(d,'Chỉ dùng benchmark/'+EXPID+'/raw.csv trong ET4230_BENCHMARK_FINAL.zip; không nối raw con hoặc smoke. Kiểm được 1.440 run_id duy nhất, 135 session, 27 cấu hình và 54 nhóm cấu hình×hướng: toàn bộ SUCCESS, 0 FAILED/invalid/missing, checksum flag true, size/duration/Mbps hợp lệ. Thống kê và tổng repetition makespan khớp summary.json trong tolerance 1e−9. Phân tích kiểm lại evidence đã ghi, không hash lại payload vì ZIP không chứa các tệp nhị phân.')
    heading(d,prefix+'2. Chỉ số và đơn vị thống kê',2)
    p(d,'Throughput từng Client (Mbps) = 8 × file_size_bytes / (1.000.000 × transfer_time_s). Timer từ trước request tới completion/checksum và rename download; không gồm connect, source prehash upload, barrier, metadata/CSV. File dùng MB=10⁶ byte; chunk dùng KiB=1.024 byte. 1 MB/s = 8 Mbps. Đây là application throughput, không phải wire rate hoặc tốc độ ghi đĩa bền vững.')
    p(d,'Mean/median/sample std (mẫu số n−1) tính trên SUCCESS hợp lệ từng cấu hình×hướng. Error rate = FAILED/recorded attempted; invalid hoặc missing làm pipeline dừng thay vì âm thầm bỏ dòng. R=5 cho n=5/25/50 transfer theo C=1/5/10; worker cùng phiên chia sẻ tài nguyên nên n=50 không phải 50 repetitions độc lập. Hình vẽ mean của 5 repetition means và SD giữa 5 means, không phải CI; bảng dùng pooled transfer SD.')
    p(d,'Combined verified batch goodput (Mbps) = 8 × tổng byte SUCCESS upload+download / (1.000.000 × repetition makespan_s). Makespan từ trước tạo worker pool tới cleanup, có connect/prehash/barrier/hai hướng. Không cộng các Mbps với cửa sổ khác nhau. Mỗi worker upload rồi download; các worker có thể đang ở khác hướng, nên đây là mixed workload. Đóng góp từng hướng chia cùng makespan không phải throughput một pha thuần. Total experiment wall-clock theo summary là '+fmt(952.9997212)+' s, không thay makespan từng config.')
    heading(d,prefix+'3. Kết quả định lượng',2)
    subset=[r for r in CONFIGS if int(r['source_size_bytes'])==50000000]
    data=[]
    for c in [1,5,10]:
        for chunk in [16384,65536,262144]:
            pair={r['direction']:r for r in subset if int(r['num_clients'])==c and int(r['chunk_size_bytes'])==chunk}
            agg=next(r for r in AGG if int(r['num_clients'])==c and int(r['chunk_size_bytes'])==chunk and int(r['source_size_bytes'])==50000000)
            data.append([c,chunk//1024,fmt(pair['upload']['mean_mbps'])+' ± '+fmt(pair['upload']['std_mbps']),fmt(pair['download']['mean_mbps'])+' ± '+fmt(pair['download']['std_mbps']),fmt(agg['mean_mbps'])])
    table(d,'Bảng 3. File 50 MB: mean ± pooled transfer SD; đơn vị Mbps',['C','KiB','Upload / Client','Download / Client','Combined'],data)
    p(d,'Mỗi cấu hình R=5; n/hướng=5/25/50 theo C, error rate quan sát 0%. Median và toàn bộ 54 nhóm ở Phụ lục A. Combined là mean qua 5 batch ratios, không ratio của bytes gộp trên sum makespan.')
    picture(d,'clients','Hình 1. 50 MB, chunk Client 256 KiB: per-client throughput theo số Client. Điểm=mean của 5 repetition means, bar=sample SD giữa repetitions (không CI); n/hướng=5/25/50, không lỗi/thiếu. Nguồn: repetitions.csv, experiment '+EXPID+'.')
    p(d,'Khi C=1→5→10, upload mỗi Client giảm 270,588→60,554→31,422 Mbps, download giảm 183,333→50,267→23,819 Mbps. Nhiều kết nối cùng chia sẻ đường mạng/Server; không nhân băng thông mỗi Client. Makespan tăng còn do tổng byte batch tăng theo C, không tự chứng minh Server xử lý tuần tự.')
    picture(d,'chunk','Hình 2. Một Client, 50 MB: ảnh hưởng chunk 16/64/256 KiB lên hai hướng. Mean ± SD của 5 repetition means; n=R=5/hướng, 0% lỗi quan sát. Nguồn và UUID như Hình 1; Server cố định 64 KiB.')
    p(d,'Ở một Client/50 MB, upload 256 KiB đạt 270,588 so với 141,062 Mbps ở 16 KiB, tăng khoảng 91,8%; download chỉ quanh 181–183 Mbps. Chunk lớn giảm số vòng lặp/syscall là cơ chế khả dĩ, chưa được profile để xác nhận nhân quả. Không kết luận chunk lớn luôn tốt hơn ở mọi môi trường.')
    picture(d,'size','Hình 3. Một Client, chunk 256 KiB: file 1/10/50 MB và so sánh upload/download. Mean ± SD qua 5 repetition means, n=R=5/hướng; không lỗi/thiếu. Nguồn: repetitions.csv cùng experiment.')
    p(d,'Upload một Client/256 KiB tăng 181,993→251,526→270,588 Mbps khi file tăng 1→10→50 MB, phù hợp với overhead cố định được phân bổ trên nhiều byte; cache/thứ tự vẫn có thể gây nhiễu. Upload không luôn chậm hơn download: ở 16 KiB/50 MB, download 182,048 > upload 141,062; ở 256 KiB thì quan hệ đảo chiều. File nhỏ 1 MB, một Client/64 KiB download có mean 96,648, median 86,034, std 38,256 Mbps (CV≈39,6%); không xóa lượt chậm khi chưa có quy tắc outlier định trước.')
    picture(d,'aggregate','Hình 4. File 50 MB, chunk 256 KiB: combined verified goodput và full repetition makespan theo C. Mean ± sample SD qua R=5; khối lượng batch tăng theo C. Nguồn: aggregate.csv và repetition manifests, cùng UUID ở Hình 1.')
    p(d,'Combined goodput C=1/5/10 là 212,761/266,886/262,615 Mbps; makespan mean 3,761/15,015/30,555 s. Từ 5 lên 10 Client, goodput thấp hơn khoảng 1,6%, cho thấy gần plateau trong batch này. Ở 16/64 KiB, plateau cũng quanh 249–251 Mbps. Nếu ưu tiên goodput file lớn, 5 Client/256 KiB là lựa chọn phù hợp trong lần đo; nếu ưu tiên tốc độ một upload lớn, chọn một Client/256 KiB. Không khẳng định tối ưu phổ quát hoặc ý nghĩa thống kê khi chưa có kiểm định/CI.')
    heading(d,prefix+'4. Biến động và giới hạn',2)
    p(d,'Plateau tổng và giảm tốc độ mỗi Client phù hợp với giới hạn tài nguyên chia sẻ: Wi-Fi/AP airtime, CPU/hash, disk I/O, OS scheduling hoặc TCP flow/congestion control. Chưa có counters/profile/pcap để xác định nghẽn ở thành phần nào. Prehash/upload có thể làm ấm cache trước download; thứ tự cố định clients→chunk→filename→repetition có thể trộn hiệu ứng thời gian. Đổi thư mục không tương đương flush cache, SUCCESS không đồng nghĩa fsync.')
    p(d,'Một laptop nhiều socket dùng chung NIC, khác nhiều laptop Wi-Fi. Chỉ một cặp máy/LAN/batch và R=5 nên phạm vi khái quát còn hẹp. 0% lỗi trong 1.440 lượt không chứng minh xác suất lỗi bằng 0. Metadata là snapshot do vận hành thu; không tự chứng nhận phiên bản tiến trình Server hoặc đường mạng. Kết quả phân tích chờ Hưng review trước khi chốt nghiệm thu.')


def appendices(d):
    heading(d,'PHỤ LỤC A. THỐNG KÊ ĐẦY ĐỦ',newpage=True)
    p(d,'Đơn vị Mbps; Std là sample SD trên transfer SUCCESS, không phải SD của repetition means trên hình. Mọi nhóm có R=5, failed/invalid/missing=0; n success=attempted. Error rate ghi theo phần trăm.')
    data=[[r['num_clients'],int(r['chunk_size_bytes'])//1024,int(r['source_size_bytes'])//1000000,'U' if r['direction']=='upload' else 'D',r['completed_transfers'],fmt(r['mean_mbps']),fmt(r['median_mbps']),fmt(r['std_mbps']),'0%'] for r in CONFIGS]
    table(d,'Bảng A1. Toàn bộ 54 nhóm cấu hình × hướng (U=upload, D=download)',['C','KiB','MB','Hướng','n','Mean','Median','Std','Lỗi'],data)
    heading(d,'PHỤ LỤC B. TÁI LẬP VÀ TRUY VẾT',newpage=True)
    p(d,'Từ gốc repository trên PowerShell, dùng môi trường et4230 (Python 3.11). Lệnh phân tích không xóa storage, không sửa raw và không nối các CSV con:')
    for text in ['conda activate et4230','python -m pip install -r requirements.txt','python scripts/analyze_benchmark.py --source results/sprint4/official/source --output results/sprint4/official/processed','python -m unittest discover -s tests -p test_benchmark_analysis.py -v']:
        x=d.add_paragraph(text);x.paragraph_format.space_after=Pt(4)
        for r in x.runs:r.font.size=Pt(10)
    p(d,'Chuỗi truy vết: hình/bảng → processed statistics/repetitions/aggregate CSV → run_id/session/environment UUID → raw và manifests. Provenance lưu SHA-256 input/output/script và phiên bản dựng ảnh. summary-comparison.csv gồm 378 đối chiếu count/statistics; tổng makespan từng nhóm cũng được kiểm trong script. Các hình rút gọn trong Word dùng cùng processed CSV; bộ PNG đủ ma trận nằm ở results/sprint4/official/processed/.')
    p(d,'Experiment UUID: '+EXPID)
    p(d,'Raw SHA-256: '+RAW_SHA)
    p(d,'Kiểm chứng pipeline: 4 unittest groups với mutation subcases PASS trên Linux/Python 3.12.14; kiểm ảnh, link và tái tạo artifacts. Không nhận đã tự chạy lại LAN/full runtime pytest. Trước khi nghiệm thu, nhóm xác nhận lệnh trên Windows/Python 3.11 và review PR #19.')
    heading(d,'TÀI LIỆU THAM KHẢO',newpage=True)
    for text in ['[1] IETF. RFC 9293 — Transmission Control Protocol. https://www.rfc-editor.org/rfc/rfc9293.',
                 '[2] Python Software Foundation. socket và time.perf_counter. https://docs.python.org/3/library/time.html#time.perf_counter.',
                 '[3] Mã nguồn ET4230-file-sharing, commit '+COMMIT+'. https://github.com/HwngBop/ET4230-file-sharing/tree/'+COMMIT+'.',
                 '[4] Dataset ET4230_BENCHMARK_FINAL.zip, experiment '+EXPID+', raw.csv tổng, experiment.json, summary.json và repetition/environment manifests.',
                 '[5] scripts/analyze_benchmark.py; results/sprint4/official/processed/provenance.json; report/sprint4/benchmark-results.md. PR #19: https://github.com/HwngBop/ET4230-file-sharing/pull/19.',
                 '[6] PR #20, chương Client/Protocol tại commit 38bd81f512f5a8cfc087e8e90ae94c2a593f64dc; kết quả chức năng do tác giả báo, không đưa vào n benchmark.']:
        p(d,text)


def lists(d,standalone):
    heading(d,'DANH MỤC BẢNG VÀ HÌNH')
    entries = ['Bảng 2. Thiết bị và metadata thực nghiệm.','Bảng 3. Thống kê file 50 MB.','Bảng A1. Thống kê đầy đủ 54 nhóm.','Hình 1. Ảnh hưởng số Client — 50 MB/256 KiB.','Hình 2. Ảnh hưởng chunk — một Client/50 MB.','Hình 3. Ảnh hưởng file size và so sánh hai hướng — một Client/256 KiB.','Hình 4. Combined goodput và makespan — 50 MB/256 KiB.']
    if not standalone:entries.insert(0,'Bảng 1. Thành phần hệ thống.')
    for text in entries:p(d,text)


for standalone,name in [(False,'Bao_cao_TCP_tong_hop'),(True,'S4_04_Nguyet_ket_qua_va_danh_gia')]:
    d=init();front(d,standalone);lists(d,standalone)
    if not standalone:
        heading(d,'LỜI MỞ ĐẦU',newpage=True)
        p(d,'Báo cáo trình bày ứng dụng chia sẻ tệp TCP với kiểm tra toàn vẹn, xử lý đồng thời và nền tảng đo thực nghiệm. Phần lý thuyết tập trung vào cơ chế được dùng trong code; phần kết quả phân biệt kiểm thử chức năng với benchmark LAN. Số liệu thực lấy từ một raw tổng duy nhất, được kiểm với summary và liên kết tới mã/UUID/hash để tái lập.')
        theory(d)
    experiment(d,standalone)
    heading(d,'KẾT LUẬN',newpage=True)
    p(d,'Trong dataset LAN bàn giao, hệ thống hoàn tất 1.440 lượt với checksum hợp lệ và không có failure được ghi nhận. Tăng số Client làm throughput mỗi Client giảm, trong khi combined batch goodput gần plateau từ 5 lên 10 Client. Chunk 256 KiB có lợi cho upload lớn trong lần đo; khác biệt upload/download phụ thuộc cấu hình. Các kết luận giới hạn ở một cặp máy/batch với R=5 và cần review trước nghiệm thu. Không quy mọi biến động cho Wi-Fi hoặc coi cấu hình quan sát tốt nhất là tối ưu phổ quát.')
    appendices(d)
    d.core_properties.title='ET4230 — Kết quả thực nghiệm LAN' if standalone else 'ET4230 — Báo cáo chia sẻ tệp TCP'
    d.save(OUT/(name+'.docx'))
print('Built two reports with 54-group appendix and four data-derived figures.')
