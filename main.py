"""只补齐本次指定课程已有的转录。无需再登录学校，重跑时跳过已发送记录。"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from src.runtime import config
from src.ai import bucketer
from src.ai.summarizer import Summarizer
from src.api.emailer import Emailer
from src.data.database import Database


def summarize_one(row, pages, position):
    worker = Summarizer()
    worker.providers = [p for p in worker.providers if p['name']=='modelscope']
    if len(worker.providers)!=1:
        raise RuntimeError('ModelScope unavailable')
    # 分散首选模型，单个端点异常时仍可按顺序回退。
    provider = worker.providers[0]
    models = provider['models']
    offset = position % min(len(models), 3)
    provider['models'] = models[offset:] + models[:offset]
    text, _ = bucketer.assemble(row['transcript'], None, pages)
    return worker.summarize(row['course_title'], text)


def recover(db, mailer, cid):
    rows = [dict(r) for r in db.conn.execute(
        """SELECT l.*, c.title AS course_title FROM lectures l
           JOIN courses c ON c.course_id=l.course_id
           WHERE l.course_id=? ORDER BY l.date, l.sub_title, l.sub_id""", (cid,))]
    if len(rows)!=15 or not all((r['transcript'] or '').strip() for r in rows):
        raise RuntimeError('Unexpected lecture count or missing transcript')
    # 工作线程只执行模型请求。主线程逐节提交，保留已完成部分。
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(summarize_one, r, db.get_done_ppt_pages(r['sub_id']), i): i
                for i,r in enumerate(rows) if not r['summary'] and not r['emailed_at']}
        for job in as_completed(jobs):
            i=jobs[job]
            row=rows[i]
            sid=row['sub_id']
            try:
                result, model=job.result()
                if not model or not result.strip():
                    raise ValueError('No summary')
            except Exception as exc:
                db.update_error(sid,'summarize',type(exc).__name__)
                print('SUMMARY_FAILED',i+1,type(exc).__name__)
                continue
            db.update_summary(sid,result,model)
            db.clear_error(sid)
            db.mark_processed(sid)
            row['summary']=result
            print('SUMMARY_OK',i+1,model,len(result),flush=True)
    if not all(r['summary'] for r in rows):
        raise RuntimeError('Incomplete summaries, saved successes for retry')
    # 每五节单独发送；仅在 SMTP 接受后记录，重试时跳过已成功的批次。
    for start in range(0,len(rows),5):
        items=[r for r in rows[start:start+5] if not r['emailed_at']]
        if not items:
            continue
        label=f'第 {start+1}–{start+5} 讲'
        for item in items:
            item['course_title']+=' · '+label
        if not mailer.send(items):
            raise RuntimeError('SMTP submission failed')
        db.mark_emailed_batch([r['sub_id'] for r in items])
        print('BATCH_ACCEPTED',start//5+1,len(items),flush=True)
    count=db.conn.execute("SELECT count(*) FROM lectures WHERE course_id=? AND emailed_at IS NOT NULL AND length(summary)>0",(cid,)).fetchone()[0]
    if count!=len(rows):
        raise RuntimeError('Incomplete delivery records')
    print('DELIVERY_VERIFIED',count)


if __name__=='__main__':
    if len(config.COURSE_IDS)!=1 or not all((config.SMTP_EMAIL,config.SMTP_PASSWORD,config.RECEIVER_EMAIL)):
        raise SystemExit('Missing delivery configuration')
    recover(Database(),Emailer(),config.COURSE_IDS[0])
