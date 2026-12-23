"""Build the offline oral-exam practice page and Markdown question bank.

This formats study content only; it does not process benchmark data or plots.
Run from any directory: python scripts/build_defense_materials.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'report' / 'defense'

PAGE = r'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>ET4230 · Luyện bảo vệ</title>
<style>
:root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#182b43;background:#f0f4f8;line-height:1.65}*{box-sizing:border-box}body{margin:0}header{background:#142c48;color:white;padding:32px max(20px,calc((100vw - 1080px)/2))}h1{font-size:clamp(24px,4vw,36px);margin:0 0 8px}header p{margin:4px 0;color:#d5e3f2}header .meta{color:#d5e3f2}main{max-width:1120px;margin:auto;padding:24px 20px 48px}nav,.filters,.actions,.grading{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}button,input,select,textarea{font:inherit}button{border:1px solid #57738f;border-radius:9px;background:white;color:#183754;padding:10px 16px;cursor:pointer}button.primary{background:#185c7d;color:white;border-color:#185c7d}button:hover{filter:brightness(.95)}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #edac36;outline-offset:3px}button:disabled{opacity:.5;cursor:default}input,select,textarea{border:1px solid #a7b7c9;border-radius:8px;padding:10px;background:white;color:#182b43}.filters label{display:flex;flex-direction:column;gap:4px;flex:1;min-width:190px}.card{background:white;border:1px solid #d9e2ed;border-radius:15px;padding:clamp(18px,4vw,30px);box-shadow:0 6px 22px #1936500a}h2{line-height:1.45;margin:12px 0 20px;font-size:clamp(21px,3vw,27px)}.meta{color:#4d627c;font-size:14px}.tag{display:inline-block;padding:3px 9px;border-radius:7px;background:#e8f1f8;font-size:14px;margin:0 8px 5px 0}textarea{display:block;width:100%;min-height:140px;resize:vertical;margin-top:8px}.answer{border-left:4px solid #18816e;background:#f0faf7;padding:16px;margin-top:22px}.follow{background:#fff7e7;border-radius:8px;padding:14px;margin:16px 0}.sources a{display:block;overflow-wrap:anywhere;color:#175d85}.status{padding:12px 0;min-height:45px;color:#3b516b}#timer{font-weight:700;color:#923d1c}.notice{border:1px solid #b7c9de;background:#eaf1f8;border-radius:9px;padding:12px 16px;font-size:14px}progress{width:100%;height:13px;accent-color:#187e79}small{color:#546a82}.result{padding:18px;border-radius:12px;background:#eaf5f1;margin-top:18px}footer{margin:20px 0;color:#52677e;font-size:14px}[hidden]{display:none!important}@media print{header{background:none;color:#142c48}header p{color:#142c48}nav,.filters,.actions,.grading,textarea,.notice{display:none}main{max-width:none}.card{box-shadow:none}#answer{display:block!important}}
</style></head><body>
<header><p>ET4230 · TCP FILE SHARING</p><h1>Hiểu code. Giải thích bằng chứng.</h1><p>__COUNT__ câu hỏi vấn đáp · Lý thuyết, xử lý lỗi, measurement và thống kê</p><p id="revision" class="meta"></p></header>
<main><div class="notice">Đáp án và câu hỏi hoạt động offline. Tự trả lời trước khi xem gợi ý. Điểm là tự đánh giá, không có bộ chấm tự động và không phải chứng nhận hiểu biết. B01 gồm 135 phiên và 1.440 lượt. Kết quả chạy thử được trình bày riêng.</div>
<nav aria-label="Chế độ luyện tập"><button id="practice" class="primary">Luyện theo chủ đề</button><button id="exam">Thi thử 10 câu / 10 phút</button><button id="review">Câu cần ôn lại</button><button id="reset">Xóa tiến độ</button></nav>
<div class="filters"><label>Chủ đề<select id="topic"><option value="">Tất cả chủ đề</option></select></label><label>Độ sâu<select id="level"><option value="">Mọi mức</option><option value="1">1 · Nền tảng</option><option value="2">2 · Giải thích code</option><option value="3">3 · Phản biện sâu</option></select></label><label>Tìm câu hỏi<input id="search" type="search" placeholder="Ví dụ: SHA, GIL, makespan…"></label></div>
<div class="status" role="status" aria-live="polite"><span id="status"></span> <span id="timer"></span></div><progress id="progress" value="0" max="__COUNT__" aria-label="Tiến độ tự đánh giá"></progress>
<section class="card" id="card" aria-label="Câu hỏi"><div id="meta"></div><h2 id="question"></h2><label for="response">Trình bày bằng lời của mình: ý chính → cơ chế → code/bằng chứng → giới hạn</label><textarea id="response" placeholder="Ghi câu trả lời hoặc tự nói thành tiếng rồi ghi các ý chính…"></textarea>
<div class="actions"><button id="reveal" class="primary">Xem trả lời mẫu</button><button id="previous">Câu trước</button><button id="next">Câu tiếp</button><button id="shuffle">Trộn câu hỏi</button></div>
<section id="answer" hidden class="answer"><h3>Trả lời mẫu</h3><p id="model"></p><div class="follow"><strong>Thầy có thể hỏi tiếp</strong><p id="follow"></p><details id="hint"><summary>Đối chiếu câu trả lời tiếp theo</summary><p id="solution"></p></details></div><div class="sources" id="sources"></div><p><small>Mở code, chỉ đúng hàm và giải thích một lỗi trước khi tự chấm. Link mã nguồn main cần mạng khi mở từ file HTML riêng; đáp án không cần mạng.</small></p>
<div class="grading" aria-label="Tự đánh giá"><button data-grade="0">0 · Chưa giải thích được</button><button data-grade="1">1 · Đúng một phần</button><button data-grade="2">2 · Giải thích + dẫn chứng được</button></div></section></section>
<section id="summary" class="result" hidden aria-live="polite"></section><footer>Tiến độ/ghi chú chỉ lưu trong trình duyệt này nếu localStorage khả dụng. Không gửi câu trả lời ra mạng. Dữ liệu benchmark và kết quả thống kê không được tạo bởi trang này. <a href="defense-guide.md">Sổ tay</a> · <a href="question-bank.md">Toàn bộ câu hỏi</a> · <a href="../sprint4/benchmark-results.md">Trạng thái S4-04</a></footer></main>
<script type="application/json" id="bank-data">__BANK__</script>
<script>
'use strict';
const bank=JSON.parse(document.getElementById('bank-data').textContent);
const $=id=>document.getElementById(id), storageKey='et4230-defense-v1';
let saved={grades:{},notes:{}};try{const data=JSON.parse(localStorage.getItem(storageKey));if(data&&typeof data==='object')saved={grades:data.grades||{},notes:data.notes||{}}}catch{}
let mode='practice',queue=[],index=0,revealed=false,clock=null,deadline=0,examGrades={};
function persist(){try{localStorage.setItem(storageKey,JSON.stringify(saved))}catch{}}
function shuffled(xs){const arr=[...xs];for(let i=arr.length-1;i>0;i--){let j=Math.floor(Math.random()*(i+1));[arr[i],arr[j]]=[arr[j],arr[i]]}return arr}
function matches(q){let term=$('search').value.trim().toLocaleLowerCase('vi');return(!$('topic').value||q.topic===$('topic').value)&&(!$('level').value||String(q.level)===$('level').value)&&(!term||(q.question+' '+q.answer+' '+q.follow_up).toLocaleLowerCase('vi').includes(term))}
function stopClock(){if(clock!==null)clearInterval(clock);clock=null;$('timer').textContent=''}
function current(){return queue[index]}
function updateStatus(){const learned=bank.questions.filter(q=>saved.grades[q.id]===2).length;$('progress').value=learned;$('status').textContent=(queue.length?`${mode==='exam'?'Thi thử':mode==='review'?'Ôn lại':'Luyện tập'} · ${index+1}/${queue.length}`:'Không có câu phù hợp.')+` · Đã tự chấm mức 2: ${learned}/${bank.questions.length}`}
function render(){revealed=false;$('answer').hidden=true;$('summary').hidden=true;const q=current();$('card').hidden=!q;if(!q){updateStatus();return}const meta=$('meta');meta.replaceChildren();for(const text of [q.id,q.topic,`Mức ${q.level}`]){const t=document.createElement('span');t.className='tag';t.textContent=text;meta.append(t)}$('question').textContent=q.question;$('response').value=saved.notes[q.id]||'';$('model').textContent=q.answer;$('follow').textContent=q.follow_up;$('solution').textContent=q.follow_answer;$('hint').open=false;const sources=$('sources');sources.replaceChildren();for(const s of q.sources){const a=document.createElement('a');a.textContent=`${s.path}:${s.line}${s.symbol?' · '+s.symbol:''}`;a.href=s.url;a.target='_blank';a.rel='noopener noreferrer';sources.append(a)}$('previous').disabled=index===0;$('next').textContent=mode==='exam'&&index===queue.length-1?'Kết thúc thi thử':'Câu tiếp';$('shuffle').disabled=mode==='exam';document.querySelectorAll('[data-grade]').forEach(b=>b.disabled=false);updateStatus()}
function lockFilters(locked){
  for(const id of ['topic','level','search'])$(id).disabled=locked;
}
function selectMode(nextMode){stopClock();lockFilters(false);mode=nextMode;$('summary').hidden=true;let eligible=bank.questions.filter(matches);if(mode==='review')eligible=eligible.filter(q=>Object.hasOwn(saved.grades,q.id)&&saved.grades[q.id]<2);queue=mode==='exam'?shuffled(eligible).slice(0,10):eligible;index=0;examGrades={};render();if(mode==='exam'&&queue.length){lockFilters(true);deadline=Date.now()+600000;tick();clock=setInterval(tick,1000)}}
function tick(){let left=Math.max(0,Math.ceil((deadline-Date.now())/1000));$('timer').textContent=`Còn ${Math.floor(left/60)}:${String(left%60).padStart(2,'0')}`;if(left===0)finishExam('Hết thời gian')}
function finishExam(reason='Hoàn tất thi thử'){stopClock();const count=queue.length,scored=queue.filter(q=>Object.hasOwn(examGrades,q.id));const points=scored.reduce((n,q)=>n+examGrades[q.id],0);const weak=[...new Set(queue.filter(q=>!Object.hasOwn(examGrades,q.id)||examGrades[q.id]<2).map(q=>q.topic))];$('summary').hidden=false;$('summary').textContent=`${reason}. Tự chấm ${points}/${count*2} điểm; ${scored.length}/${count} câu đã chấm. Câu chưa chấm không được tính là đã hiểu. Cần ôn: ${weak.join('; ')||'hãy mở code và thử câu hỏi tiếp'}. Điểm này không phải đánh giá tự động.`;mode='exam-finished';lockFilters(false);$('card').hidden=true;$('status').textContent='Thi thử đã kết thúc. Chọn chế độ để luyện tiếp.'}
$('reveal').addEventListener('click',()=>{if(!current())return;revealed=true;$('answer').hidden=false});
$('response').addEventListener('input',()=>{if(current()){saved.notes[current().id]=$('response').value;persist()}});
document.querySelectorAll('[data-grade]').forEach(button=>button.addEventListener('click',()=>{if(!revealed||!current())return;const grade=Number(button.dataset.grade);saved.grades[current().id]=grade;if(mode==='exam')examGrades[current().id]=grade;persist();updateStatus();$('status').textContent+=` · Đã lưu mức ${grade} cho ${current().id}.`}));
$('next').addEventListener('click',()=>{if(!queue.length)return;if(index<queue.length-1){index++;render()}else if(mode==='exam')finishExam();else{index=0;render()}});
$('previous').addEventListener('click',()=>{if(index>0){index--;render()}});
$('shuffle').addEventListener('click',()=>{if(mode==='exam')return;queue=shuffled(queue);index=0;render()});
for(const id of ['topic','level','search'])$(id).addEventListener(id==='search'?'input':'change',()=>{if(mode==='exam'&&queue.length)return;selectMode(mode==='review'?'review':'practice')});
$('practice').addEventListener('click',()=>selectMode('practice'));$('review').addEventListener('click',()=>selectMode('review'));$('exam').addEventListener('click',()=>selectMode('exam'));
$('reset').addEventListener('click',()=>{if(!confirm('Xóa toàn bộ ghi chú và tiến độ tự chấm trên trình duyệt này?'))return;saved={grades:{},notes:{}};persist();selectMode('practice')});
for(const topic of [...new Set(bank.questions.map(q=>q.topic))]){const o=document.createElement('option');o.value=topic;o.textContent=topic;$('topic').append(o)}
$('revision').textContent='Mã đối chiếu: '+bank.base_commit.slice(0,7)+' · B01 · 54 nhóm đã đối chiếu · 6 biểu đồ';selectMode('practice');
</script></body></html>
'''


def build():
    bank = json.loads((TARGET / 'question-bank.json').read_text(encoding='utf-8'))
    inventory = json.loads((TARGET / 'source-inventory.json').read_text(encoding='utf-8'))
    if inventory['base_commit'] != bank['base_commit']:
        raise ValueError('Question bank and source inventory must reference the same revision')
    known = {entry['path'] for entry in inventory['files']}
    count = len(bank['questions'])
    if len({q['id'] for q in bank['questions']}) != count:
        raise ValueError('Duplicate question ID')
    headings = [f'# {count} câu hỏi bảo vệ ET4230', '',
                'Mã đối chiếu: `' + bank['base_commit'] + '`. Trả lời trước khi mở đáp án; câu hỏi tiếp dùng để kiểm tra chiều sâu.', '',
                '[Sổ tay](defense-guide.md) · [Quiz offline](quiz.html) · [S4-04](../sprint4/benchmark-results.md)', '']
    topic = None
    for q in bank['questions']:
        if q['topic'] != topic:
            topic = q['topic']
            headings += ['## ' + topic, '']
        headings += [f"### {q['id']} · Mức {q['level']} · {q['question']}", '', q['answer'], '',
                     '**Hỏi tiếp:** ' + q['follow_up'], '', '**Gợi ý:** ' + q['follow_answer'], '', '**Dẫn chứng:**']
        for s in q['sources']:
            path = s['path']
            if path in known:
                s['url'] = f"https://github.com/HwngBop/ET4230-file-sharing/blob/{bank['base_commit']}/{path}#L{s['line']}"
            else:
                s['url'] = '../../' + path + '#L' + str(s['line'])
            headings.append(f"- [{path}:{s['line']}]({'../../' + path}#L{s['line']})" + (' — `' + s['symbol'] + '`' if s['symbol'] else ''))
        headings.append('')
    (TARGET / 'question-bank.md').write_text('\n'.join(headings) + '\n', encoding='utf-8')
    payload = json.dumps(bank, ensure_ascii=False).replace('<', '\\u003c')
    (TARGET / 'quiz.html').write_text(PAGE.replace('__COUNT__', str(count)).replace('__BANK__', payload), encoding='utf-8')
    print(f"Built {len(bank['questions'])} questions: {TARGET.relative_to(ROOT)}/quiz.html and question-bank.md")


if __name__ == '__main__':
    build()
