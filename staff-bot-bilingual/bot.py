#!/usr/bin/env python3
import csv, getpass, io, json, os, secrets, sqlite3, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
TZ = timezone(timedelta(hours=7))
def now(): return datetime.now(TZ).strftime('%Y-%m-%d %H:%M')
def keyboard(*rows): return {'inline_keyboard': [[{'text':label,'callback_data':data} for label,data in row] for row in rows]}

class API:
    def __init__(self, token): self.token=token
    def call(self, method, **data):
        req=urllib.request.Request('https://api.telegram.org/bot'+self.token+'/'+method, data=json.dumps(data).encode(), headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=45) as r: result=json.load(r)
        except urllib.error.HTTPError as e:
            try: detail=json.loads(e.read()).get('description','')
            except Exception: detail=''
            raise RuntimeError(f'Telegram {method}: HTTP {e.code} {detail}') from None
        except (OSError, ValueError): raise RuntimeError(f'Telegram {method}: connection failed') from None
        if not result.get('ok'): raise RuntimeError(f'Telegram {method} failed')
        return result['result']

class Bot:
    def __init__(self, api, db):
        self.api=api; self.db=db; db.row_factory=sqlite3.Row
        db.executescript('''CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS staff(id INTEGER PRIMARY KEY,name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,created TEXT NOT NULL,closed INTEGER NOT NULL DEFAULT 0,proof INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS assignments(task INTEGER NOT NULL,staff INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'pending',finished TEXT,photo TEXT,PRIMARY KEY(task,staff));
        CREATE TABLE IF NOT EXISTS flow(id INTEGER PRIMARY KEY,kind TEXT NOT NULL,task INTEGER);
        ''')
        for k in ('owner_code','staff_code'):
            if not self.setting(k): self.set(k,secrets.token_urlsafe(12))
    def setting(self,k):
        r=self.db.execute('SELECT v FROM settings WHERE k=?',(k,)).fetchone(); return r[0] if r else None
    def set(self,k,v):
        self.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(k,str(v))); self.db.commit()
    def owner(self,u): return self.setting('owner')==str(u)
    def member(self,u): return self.db.execute('SELECT * FROM staff WHERE id=? AND active=1',(u,)).fetchone()
    def send(self,u,text,markup=None):
        data={'chat_id':u,'text':text}
        if markup: data['reply_markup']=markup
        return self.api.call('sendMessage',**data)
    def safe(self,u,text,markup=None):
        try: self.send(u,text,markup); return True
        except RuntimeError as e: print(str(e),flush=True); return False
    def flow(self,u,kind,task=None):
        self.db.execute('INSERT OR REPLACE INTO flow VALUES (?,?,?)',(u,kind,task)); self.db.commit()
    def clear(self,u): self.db.execute('DELETE FROM flow WHERE id=?',(u,)); self.db.commit()
    def tr(self,u,en,km):
        return en if self.setting('lang:'+str(u))=='en' else km
    def language(self,u):
        self.send(u,'ជ្រើសរើសភាសា / Choose language',keyboard([('🇰🇭 ខ្មែរ','lang:km'),('🇬🇧 English','lang:en')]))
    def menu(self,u):
        if self.owner(u):
            self.send(u,self.tr(u, '👑 Manager dashboard', '👑 ផ្ទាំងគ្រប់គ្រង'),keyboard([(self.tr(u, '➕ New task', '➕ បង្កើតកិច្ចការ'),'new'),(self.tr(u, '📊 Reports', '📊 របាយការណ៍'),'reports')],[(self.tr(u, '👥 Staff', '👥 បុគ្គលិក'),'staff'),(self.tr(u, '🔗 Invite staff', '🔗 អញ្ជើញបុគ្គលិក'),'invite')],[(self.tr(u, '🔔 Remind pending', '🔔 រំលឹកអ្នកមិនទាន់បញ្ចប់'),'reminders')],[(self.tr(u,'🌐 Language','🌐 ភាសា'),'language')]))
        elif self.member(u): self.send(u,self.tr(u, '👋 Staff menu', '👋 ម៉ឺនុយបុគ្គលិក'),keyboard([(self.tr(u, '📋 My tasks', '📋 កិច្ចការរបស់ខ្ញុំ'),'tasks')],[(self.tr(u,'🌐 Language','🌐 ភាសា'),'language')]))
        else: self.send(u,self.tr(u, 'Welcome! Ask your manager for your private staff invitation link.', 'សូមស្វាគមន៍! សូមស្នើសុំតំណអញ្ជើញពីអ្នកគ្រប់គ្រង។'))
    def invite(self,u):
        name=self.setting('botname'); code=self.setting('staff_code')
        self.send(u,self.tr(u, f'Invite staff using this private link:\nhttps://t.me/{name}?start=join_{code}\nShare only with your staff. /rotateinvite creates a new link.', f'អញ្ជើញបុគ្គលិកតាមតំណឯកជននេះ៖\nhttps://t.me/{name}?start=join_{code}\nចែករំលែកតែជាមួយបុគ្គលិករបស់អ្នក។ ប្រើ /rotateinvite ដើម្បីបង្កើតតំណថ្មី។'))
    def join(self,u,code,name):
        if self.owner(u): return self.menu(u)
        if self.member(u): return self.menu(u)
        old=self.db.execute('SELECT active FROM staff WHERE id=?',(u,)).fetchone()
        if old and not old[0]: return self.send(u,self.tr(u, 'Your staff access has been disabled. Contact your manager.', 'សិទ្ធិចូលប្រើរបស់អ្នកត្រូវបានបិទ។ សូមទាក់ទងអ្នកគ្រប់គ្រង។'))
        if not self.setting('owner') or not secrets.compare_digest(code,self.setting('staff_code')): return self.send(u,self.tr(u, 'Invalid or expired invite link.', 'តំណអញ្ជើញមិនត្រឹមត្រូវ ឬផុតសុពលភាព។'))
        self.db.execute('INSERT INTO staff(id,name) VALUES (?,?)',(u,name[:80]))
        self.db.execute('INSERT OR IGNORE INTO assignments(task,staff) SELECT id,? FROM tasks WHERE closed=0',(u,)); self.db.commit()
        self.send(u,self.tr(u,f'✅ Registered as {name[:80]}. Use /name Your Name to change your display name.',f'✅ បានចុះឈ្មោះជា {name[:80]}។ ប្រើ /name ឈ្មោះរបស់អ្នក ដើម្បីប្តូរឈ្មោះ។'))
        self.safe(int(self.setting('owner')),self.tr(int(self.setting("owner")), f'👤 New staff: {name[:80]} ({u})', f'👤 បុគ្គលិកថ្មី៖ {name[:80]} ({u})')); self.menu(u); self.tasks(u)
    def task_message(self,u,t):
        proof=True; buttons=[(self.tr(u, '📷 Submit screenshot', '📷 ផ្ញើរូបថតអេក្រង់'),f'proof:{t["id"]}')] if proof else [(self.tr(u, '✅ Mark as done', '✅ សម្គាល់ថាបានបញ្ចប់'),f'done:{t["id"]}'),(self.tr(u, '📷 Screenshot', '📷 រូបថតអេក្រង់'),f'proof:{t["id"]}')]
        return self.safe(u,self.tr(u, f'📢 Task #{t["id"]}\n{t["title"]}\n', f'📢 កិច្ចការ #{t["id"]}\n{t["title"]}\n')+(self.tr(u, 'Screenshot required.', 'តម្រូវឱ្យផ្ញើរូបថតអេក្រង់ជាភស្តុតាង។') if proof else self.tr(u, 'Tap Done when finished, or submit screenshot.', 'ចុចបញ្ចប់ ឬផ្ញើរូបថតអេក្រង់។')),keyboard(buttons))
    def create(self,u,title,proof):
        proof=True  # Every new task requires screenshot evidence.
        title=title.strip()
        if not title or len(title)>1000: return self.send(u,self.tr(u, 'Enter a task description of 1–1000 characters.', 'សូមបញ្ចូលការពិពណ៌នាកិច្ចការពី 1 ដល់ 1000 តួអក្សរ។'))
        cur=self.db.execute('INSERT INTO tasks(title,created,proof) VALUES (?,?,?)',(title,now(),int(proof))); tid=cur.lastrowid
        members=self.db.execute('SELECT id FROM staff WHERE active=1').fetchall()
        self.db.executemany('INSERT INTO assignments(task,staff) VALUES (?,?)',[(tid,r[0]) for r in members]); self.db.commit(); self.clear(u)
        task=self.db.execute('SELECT * FROM tasks WHERE id=?',(tid,)).fetchone()
        sent=sum(self.task_message(r[0],task) for r in members)
        self.send(u,self.tr(u, f'✅ Task #{tid} created. Assigned to {len(members)} staff; notification sent to {sent}.', f'✅ បានបង្កើតកិច្ចការ #{tid}។ ប្រគល់ឱ្យបុគ្គលិក {len(members)} នាក់ និងផ្ញើដំណឹងបាន {sent} នាក់។'),keyboard([(self.tr(u, '📊 View report', '📊 មើលរបាយការណ៍'),f'report:{tid}')]))
    def tasks(self,u):
        rows=self.db.execute('SELECT t.*,a.status FROM tasks t JOIN assignments a ON t.id=a.task WHERE a.staff=? AND t.closed=0 ORDER BY t.id DESC',(u,)).fetchall()
        if not rows: return self.send(u,self.tr(u, 'No open tasks.', 'មិនមានកិច្ចការកំពុងដំណើរការទេ។'))
        for t in rows:
            if t['status']=='done': self.send(u,self.tr(u, f'✅ Task #{t["id"]} completed: {t["title"]}', f'✅ កិច្ចការ #{t["id"]} បានបញ្ចប់៖ {t["title"]}'))
            else: self.task_message(u,t)
    def report_list(self,u,remind=False):
        tasks=self.db.execute('SELECT * FROM tasks '+('WHERE closed=0 ' if remind else '')+'ORDER BY id DESC LIMIT 30').fetchall()
        if not tasks: return self.send(u,self.tr(u, 'No tasks yet.', 'មិនទាន់មានកិច្ចការទេ។'))
        self.send(u,self.tr(u, 'Select a task (latest 30):', 'ជ្រើសរើសកិច្ចការ (30 ចុងក្រោយ)៖'),keyboard(*[[(f'#{t["id"]} {t["title"][:38]}'+(self.tr(u, ' [closed]', ' [បានបិទ]') if t['closed'] else ''),('remind:' if remind else 'report:')+str(t['id']))] for t in tasks]))
    def report(self,u,tid):
        t=self.db.execute('SELECT * FROM tasks WHERE id=?',(tid,)).fetchone()
        if not t: return self.send(u,self.tr(u, 'Task not found.', 'រកមិនឃើញកិច្ចការ។'))
        rows=self.db.execute('SELECT a.*,s.name,s.active FROM assignments a JOIN staff s ON s.id=a.staff WHERE task=? ORDER BY a.status,s.name COLLATE NOCASE',(tid,)).fetchall()
        done=[r for r in rows if r['status']=='done']; pending=[r for r in rows if r['status']!='done']; pct=round(100*len(done)/len(rows)) if rows else 0
        lines=[self.tr(u, f'📊 Task #{tid}', f'📊 កិច្ចការ #{tid}')+(self.tr(u, ' (closed)', ' (បានបិទ)') if t['closed'] else ''),t['title'],self.tr(u, f'{len(done)}/{len(rows)} completed ({pct}%)', f'បានបញ្ចប់ {len(done)}/{len(rows)} ({pct}%)'),self.tr(u, f'✅ Done: {len(done)} | ⏳ Pending: {len(pending)}', f'✅ បានបញ្ចប់៖ {len(done)} | ⏳ មិនទាន់បញ្ចប់៖ {len(pending)}'),'',self.tr(u, '✅ Completed', '✅ បានបញ្ចប់')]
        lines += [f'• {r["name"]} — {r["finished"]}'+(' 📷' if r['photo'] else '')+(self.tr(u, ' (inactive)', ' (បិទសិទ្ធិ)') if not r['active'] else '') for r in done] or [self.tr(u, 'None', 'គ្មាន')]
        lines += ['',self.tr(u, '⏳ Pending', '⏳ មិនទាន់បញ្ចប់')] + ([f'• {r["name"]}'+(self.tr(u, ' (inactive)', ' (បិទសិទ្ធិ)') if not r['active'] else '') for r in pending] or [self.tr(u, 'None', 'គ្មាន')])
        text='\n'.join(lines); parts=[]
        while len(text)>3500:
            split=text.rfind('\n',0,3500); split=split if split>0 else 3500; parts.append(text[:split]); text=text[split:].lstrip('\n')
        for part in parts: self.send(u,part)
        markup=keyboard([(self.tr(u, '🔄 Refresh', '🔄 ធ្វើបច្ចុប្បន្នភាព'),f'report:{tid}')],[(self.tr(u, '🔔 Remind pending', '🔔 រំលឹកអ្នកមិនទាន់បញ្ចប់'),f'remind:{tid}'),(self.tr(u, '🔒 Close task', '🔒 បិទកិច្ចការ'),f'closeask:{tid}')]) if not t['closed'] else keyboard([(self.tr(u, '🔄 Refresh', '🔄 ធ្វើបច្ចុប្បន្នភាព'),f'report:{tid}')])
        self.send(u,text,markup)
    def stafflist(self,u):
        rows=self.db.execute('SELECT * FROM staff ORDER BY name').fetchall(); lines=[self.tr(u, '👥 Staff directory', '👥 បញ្ជីបុគ្គលិក'),self.tr(u, 'Use /remove ID or /restore ID to manage access.', 'ប្រើ /remove ID ឬ /restore ID ដើម្បីគ្រប់គ្រងសិទ្ធិ។')]+[f'{"✅" if r["active"] else "🚫"} {r["name"]} — {r["id"]}' for r in rows]
        buf=''
        for line in lines:
            if len(buf)+len(line)>3500: self.send(u,buf); buf=''
            buf+=line+'\n'
        self.send(u,buf or self.tr(u, 'No staff.', 'មិនមានបុគ្គលិកទេ។'))
    def remind(self,u,tid):
        t=self.db.execute('SELECT * FROM tasks WHERE id=? AND closed=0',(tid,)).fetchone()
        if not t: return self.send(u,self.tr(u, 'Task is closed or missing.', 'កិច្ចការត្រូវបានបិទ ឬរកមិនឃើញ។'))
        rows=self.db.execute("SELECT a.staff FROM assignments a JOIN staff s ON s.id=a.staff WHERE a.task=? AND a.status='pending' AND s.active=1",(tid,)).fetchall()
        count=sum(self.task_message(r[0],t) for r in rows); self.send(u,self.tr(u, f'🔔 Reminder sent to {count}/{len(rows)} active pending staff.', f'🔔 បានផ្ញើការរំលឹកទៅបុគ្គលិកមិនទាន់បញ្ចប់ {count}/{len(rows)} នាក់។'))
    def assignment(self,u,tid):
        return self.db.execute('SELECT t.*,a.status FROM tasks t JOIN assignments a ON t.id=a.task WHERE a.staff=? AND t.id=?',(u,tid)).fetchone()
    def complete(self,u,tid,photo=None):
        t=self.assignment(u,tid)
        if not t or t['closed']: return self.send(u,self.tr(u, 'Task is no longer available.', 'កិច្ចការនេះលែងអាចធ្វើបានទៀតហើយ។'))
        if t['status']=='done': return self.send(u,self.tr(u, 'Already completed.', 'បានបញ្ចប់រួចហើយ។'))
        if not photo: return self.send(u,self.tr(u, 'This task requires a screenshot.', 'កិច្ចការនេះតម្រូវឱ្យផ្ញើរូបថតអេក្រង់។'))
        name=self.member(u)['name']; finished=now(); owner=int(self.setting('owner'))
        self.db.execute("UPDATE assignments SET status='done',finished=?,photo=? WHERE task=? AND staff=?",(finished,photo,tid,u)); self.db.commit(); self.clear(u)
        self.safe(u,self.tr(u, f'✅ Task #{tid} marked done at {finished}.', f'✅ កិច្ចការ #{tid} បានបញ្ចប់នៅ {finished}។'))
        note=self.tr(owner, f'✅ {name} completed task #{tid}\n{t["title"]}\n{finished} (Cambodia time)', f'✅ {name} បានបញ្ចប់កិច្ចការ #{tid}\n{t["title"]}\n{finished} (ម៉ោងកម្ពុជា)')+(self.tr(owner, '\nScreenshot submitted (not verified).', '\nបានផ្ញើរូបថតអេក្រង់ (មិនទាន់បានផ្ទៀងផ្ទាត់)។') if photo else self.tr(owner, '\nSelf-reported completion.', '\nបុគ្គលិកបានរាយការណ៍ថាបញ្ចប់។'))
        self.safe(owner,note,keyboard([(self.tr(owner, '📊 Report', '📊 របាយការណ៍'),f'report:{tid}')]))
        if photo:
            try: self.api.call('sendPhoto',chat_id=owner,photo=photo,caption=self.tr(owner, f'Proof: task #{tid} — {name}', f'ភស្តុតាង៖ កិច្ចការ #{tid} — {name}'))
            except RuntimeError as e: print(str(e)); self.safe(owner,self.tr(owner, f'Screenshot delivery failed. Use /proof {tid} {u} to retrieve it.', f'ការផ្ញើរូបថតអេក្រង់មិនជោគជ័យ។ ប្រើ /proof {tid} {u} ដើម្បីទាញយក។'))
    def message(self,m):
        if m['chat']['type']!='private': return
        u=m['from']['id']; name=' '.join(filter(None,[m['from'].get('first_name'),m['from'].get('last_name')])) or str(u)
        text=m.get('text','').strip(); cmd,_,arg=text.partition(' '); cmd=cmd.split('@')[0].lower(); arg=arg.strip()
        if cmd in ('/language','/lang'): return self.language(u)
        if cmd=='/start' and arg.startswith('join_'): return self.join(u,arg[5:],name)
        if cmd=='/admin' and not self.setting('owner') and secrets.compare_digest(arg,self.setting('owner_code')):
            self.set('owner',u); self.send(u,self.tr(u, '✅ Manager access activated.', '✅ សិទ្ធិអ្នកគ្រប់គ្រងត្រូវបានបើក។')); return self.menu(u)
        if cmd in ('/start','/menu','/help'): self.clear(u); return self.menu(u)
        if cmd=='/cancel': self.clear(u); return self.menu(u)
        if not (self.owner(u) or self.member(u)): return self.send(u,self.tr(u, 'Access restricted. Ask your manager for an invitation.', 'មិនមានសិទ្ធិចូលប្រើ។ សូមស្នើសុំការអញ្ជើញពីអ្នកគ្រប់គ្រង។'))
        f=self.db.execute('SELECT * FROM flow WHERE id=?',(u,)).fetchone()
        if self.owner(u):
            if cmd=='/newtask': return self.create(u,arg,False)
            if cmd=='/newproof': return self.create(u,arg,True)
            if cmd=='/invite': return self.invite(u)
            if cmd=='/rotateinvite': self.set('staff_code',secrets.token_urlsafe(12)); return self.invite(u)
            if cmd=='/staff': return self.stafflist(u)
            if cmd=='/report': return self.report(u,int(arg)) if arg.isdigit() else self.report_list(u)
            if cmd in ('/remove','/restore') and arg.isdigit():
                n=self.db.execute('UPDATE staff SET active=? WHERE id=?',(int(cmd=='/restore'),int(arg))).rowcount; self.db.commit(); return self.send(u,self.tr(u, 'Staff access updated.', 'បានកែប្រែសិទ្ធិបុគ្គលិក។') if n else self.tr(u, 'Staff not found.', 'រកមិនឃើញបុគ្គលិក។'))
            if cmd=='/proof':
                p=arg.split()
                if len(p)==2 and all(x.isdigit() for x in p):
                    r=self.db.execute('SELECT photo FROM assignments WHERE task=? AND staff=?',(int(p[0]),int(p[1]))).fetchone()
                    if r and r[0]: return self.api.call('sendPhoto',chat_id=u,photo=r[0])
                return self.send(u,self.tr(u, 'No screenshot found. Usage: /proof TASK_ID STAFF_ID', 'រកមិនឃើញរូបថតអេក្រង់។ ប្រើ /proof TASK_ID STAFF_ID'))
            if f and f['kind'] in ('new','newproof') and text and not text.startswith('/'): return self.create(u,text,f['kind']=='newproof')
        else:
            if cmd=='/tasks': return self.tasks(u)
            if cmd=='/name' and 1<=len(arg)<=80:
                self.db.execute('UPDATE staff SET name=? WHERE id=?',(arg,u)); self.db.commit(); return self.send(u,self.tr(u, 'Name updated.', 'បានកែប្រែឈ្មោះ។'))
            if f and f['kind']=='proof' and m.get('photo'): return self.complete(u,f['task'],m['photo'][-1]['file_id'])
            if f and f['kind']=='proof': return self.send(u,self.tr(u, 'Please send a screenshot as a Telegram photo, or /cancel.', 'សូមផ្ញើរូបថតអេក្រង់ជារូបភាពក្នុង Telegram ឬប្រើ /cancel ដើម្បីបោះបង់។'))
        self.menu(u)
    def callback(self,q):
        m=q.get('message',{}); u=q['from']['id']; data=q.get('data',''); self.api.call('answerCallbackQuery',callback_query_id=q['id'])
        if m.get('chat',{}).get('type')!='private': return
        action,_,n=data.partition(':'); tid=int(n) if n.isdigit() else None
        if action=='language': return self.language(u)
        if action=='lang' and n in ('km','en'):
            self.set('lang:'+str(u),n)
            return self.menu(u)
        if self.owner(u):
            if action=='new':
                self.flow(u,'newproof'); return self.send(u,self.tr(u, 'Type your task description. Screenshot proof is required. /cancel to cancel.', 'សូមវាយបញ្ចូលការពិពណ៌នាកិច្ចការ។ តម្រូវឱ្យមានរូបថតអេក្រង់ជាភស្តុតាង។ ប្រើ /cancel ដើម្បីបោះបង់។'))
            if action in ('newplain','newproof'):
                self.flow(u,'newproof' if action=='newproof' else 'new'); return self.send(u,self.tr(u, 'Type your task description. /cancel to cancel.', 'សូមវាយបញ្ចូលការពិពណ៌នាកិច្ចការ។ ប្រើ /cancel ដើម្បីបោះបង់។'))
            if action=='reports': return self.report_list(u)
            if action=='reminders': return self.report_list(u,True)
            if action=='report' and tid: return self.report(u,tid)
            if action=='remind' and tid: return self.remind(u,tid)
            if action=='staff': return self.stafflist(u)
            if action=='invite': return self.invite(u)
            if action=='closeask' and tid: return self.send(u,self.tr(u, f'Close task #{tid}? Pending staff can no longer submit.', f'បិទកិច្ចការ #{tid} មែនទេ? បុគ្គលិកមិនទាន់បញ្ចប់នឹងមិនអាចផ្ញើភស្តុតាងបានទៀតទេ។'),keyboard([(self.tr(u, 'Confirm close', 'បញ្ជាក់ការបិទ'),f'close:{tid}'),(self.tr(u, 'Cancel', 'បោះបង់'),f'report:{tid}')]))
            if action=='close' and tid:
                self.db.execute('UPDATE tasks SET closed=1 WHERE id=?',(tid,)); self.db.commit(); return self.report(u,tid)
        elif self.member(u):
            if action=='tasks': return self.tasks(u)
            if action=='done' and tid: return self.complete(u,tid)
            if action=='proof' and tid:
                t=self.assignment(u,tid)
                if not t or t['closed'] or t['status']=='done': return self.send(u,self.tr(u, 'Task unavailable or already completed.', 'កិច្ចការមិនអាចប្រើបាន ឬបានបញ្ចប់រួចហើយ។'))
                self.flow(u,'proof',tid); return self.send(u,self.tr(u, f'📷 Send a screenshot for task #{tid} as a photo. /cancel to cancel.', f'📷 សូមផ្ញើរូបថតអេក្រង់សម្រាប់កិច្ចការ #{tid} ជារូបភាព។ ប្រើ /cancel ដើម្បីបោះបង់។'))
        self.menu(u)
    def update(self,u):
        if 'message' in u: self.message(u['message'])
        elif 'callback_query' in u: self.callback(u['callback_query'])

def main():
    os.umask(0o077)
    data_dir=Path(os.environ.get('RAILWAY_VOLUME_MOUNT_PATH') or os.environ.get('DATA_DIR') or str(BASE))
    if os.environ.get('RAILWAY_ENVIRONMENT') and not os.environ.get('RAILWAY_VOLUME_MOUNT_PATH'):
        sys.exit('Attach a persistent volume before running on Railway.')
    data_dir.mkdir(parents=True,exist_ok=True)
    config=data_dir/'config.json'
    token=os.environ.get('BOT_TOKEN','').strip()
    if not token:
        if os.environ.get('RAILWAY_ENVIRONMENT'): sys.exit('Set BOT_TOKEN in Railway Variables.')
        token=json.loads(config.read_text())['token'] if config.exists() else getpass.getpass('Paste BotFather token (hidden): ').strip()
    if not token: sys.exit('No token provided.')
    api=API(token)
    try: me=api.call('getMe')
    except RuntimeError as e: sys.exit(str(e))
    if not os.environ.get('BOT_TOKEN') and not config.exists(): config.write_text(json.dumps({'token':token})); config.chmod(0o600)
    bot=Bot(api,sqlite3.connect(data_dir/'staff.sqlite3')); bot.set('botname',me['username'])
    if not bot.setting('owner'): print(f'Open https://t.me/{me["username"]} and send /admin {bot.setting("owner_code")} (keep private)',flush=True)
    print(f'Bot @{me["username"]} running. Keep this process running. Ctrl+C to stop locally.',flush=True)
    offset=int(bot.setting('offset') or 0)
    while True:
        try:
            updates=api.call('getUpdates',offset=offset,timeout=25,allowed_updates=['message','callback_query'])
            for u in updates:
                try: bot.update(u)
                except Exception as e: print('Update error:',type(e).__name__,str(e),flush=True)
                offset=u['update_id']+1; bot.set('offset',offset)
        except RuntimeError as e: print(str(e),flush=True); time.sleep(5)
        except KeyboardInterrupt: print('\nStopped.'); return

if __name__=='__main__': main()
