import os,sqlite3,secrets
from datetime import datetime,timezone,timedelta,date
from pathlib import Path
from urllib.parse import urlsplit
from flask import Flask,g,request,session,redirect,render_template,abort,flash
from werkzeug.security import generate_password_hash,check_password_hash

app=Flask(__name__)
root=Path(os.getenv('TIS_DATA',Path(__file__).parent/'private'))
root.mkdir(exist_ok=True)
key=root/'secret'
if not key.exists():key.write_bytes(secrets.token_bytes(32))
app.config.update(SECRET_KEY=key.read_bytes(),SESSION_COOKIE_SAMESITE='Lax',MAX_CONTENT_LENGTH=65536,SESSION_COOKIE_SECURE=os.getenv('TIS_HTTPS')=='1')
tracks=['CCTV models','Chatbots & calling CRM']
states=['To do','In progress','Review','Blocked','Done']
priorities=['Critical','High','Normal','Low']
roles=['Admin','Lead','Intern','Management']
def connect():
    db=sqlite3.connect(root/'portal.sqlite',timeout=10)
    db.row_factory=sqlite3.Row
    db.execute('pragma foreign_keys=on')
    return db
with connect() as db:
    db.executescript("""
    create table if not exists users(id integer primary key,name text,login text unique,pw text,role text);
    create table if not exists projects(id integer primary key,title text,track text,priority text,due text,owner int references users,brief text);
    create table if not exists members(p int references projects,u int references users,primary key(p,u));
    create table if not exists tasks(id integer primary key,p int references projects,title text,u int references users,state text,note text,updated text);
    create table if not exists history(id integer primary key,t int references tasks,u int references users,stamp text,state text,note text);
    create table if not exists docs(id integer primary key,p int references projects,title text,url text);
    create table if not exists checkins(day text,u int references users,done text,plan text,block text,primary key(day,u));
    create table if not exists updates(day text,u int references users,p int references projects,done text,plan text,block text,primary key(day,u,p));
    """)
    if 'due' not in {r[1] for r in db.execute('pragma table_info(tasks)')}:
        db.execute('alter table tasks add column due text')
    if 'track' not in {r[1] for r in db.execute('pragma table_info(users)')}:
        db.execute('alter table users add column track text')
    if 'reset_pw' not in {r[1] for r in db.execute('pragma table_info(users)')}:
        db.execute('alter table users add column reset_pw integer default 0')
    db.execute("create unique index if not exists one_leader on users(track) where role in ('Admin','Lead')")
db.close()
def q(sql,*params):return g.db.execute(sql,params)
def one(sql,*params):return q(sql,*params).fetchone()
def field(k,required=True):
    s=request.form.get(k,'').strip()
    if required and not s:abort(400)
    return s
def choice(k,opts):
    s=field(k)
    if s not in opts:abort(400)
    return s
def day():
    return datetime.now(timezone(timedelta(hours=5,minutes=30))).date().isoformat()
@app.before_request
def init():
    g.db=connect()
    g.me=one('select id,name,role,track,reset_pw from users where id=?',session.get('uid'))
    g.today=day()
    session.setdefault('csrf',secrets.token_hex(24))
    if request.method=='POST' and request.form.get('csrf')!=session['csrf']:abort(400)
    if request.endpoint not in ['login','static'] and not g.me:return redirect('/login')
    if g.me and g.me['reset_pw'] and request.path not in ['/first-login','/save/logout/0','/login'] and request.endpoint!='static':
        return redirect('/first-login')
    g.manager=g.me and g.me['role'] in roles[:2]
@app.teardown_request
def end(e):
    if 'db' in g:g.db.close()
@app.after_request
def headers(r):
    r.headers['Cache-Control']='no-store'
    r.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    return r
def adduser(role):
    pw=field('pw')
    if len(pw)<6:abort(400,'Use 6 or more characters')
    track=choice('track',tracks) if role in ['Intern','Lead'] else None
    return q('insert into users(name,login,pw,role,track) values(?,?,?,?,?)',field('name'),field('login').lower(),generate_password_hash(pw),role,track).lastrowid
@app.route('/login',methods=['GET','POST'])
def login():
    setup=not one('select id from users')
    if request.method=='POST':
        if setup:
            q('begin immediate')
            if one('select id from users'):abort(409)
            uid=adduser('Admin')
            g.db.commit()
        else:
            user=one('select * from users where login=?',field('login').lower())
            if not user or not check_password_hash(user['pw'],field('pw')):
                flash('Check your username and password.')
                return redirect('/login')
            uid=user['id']
        session.clear()
        session['uid']=uid
        return redirect('/')
    return render_template('main.html',page='login',setup=setup)
@app.route('/first-login',methods=['GET','POST'])
def first_login():
    if not g.me['reset_pw']:return redirect('/')
    if request.method=='POST':
        if len(field('pw'))>=6 and field('pw')==field('confirm'):
            changed=q('update users set pw=?,reset_pw=0 where id=? and reset_pw=1',generate_password_hash(field('pw')),g.me['id']).rowcount
            g.db.commit()
            session.clear()
            if changed:session['uid']=g.me['id']
            return redirect('/')
        flash('Passwords must match and contain at least 6 characters.')
    return render_template('main.html',page='reset')

def allowed(p):
    if g.me['role']=='Admin':return True
    if g.me['role']=='Lead':return one('select 1 from projects where id=? and track=?',p,g.me['track'])
    return one('select 1 from members where p=? and u=?',p,g.me['id'])
@app.post('/save/<kind>/<int:i>')
def save(kind,i):
    uid=g.me['id']
    dest='/'
    if kind=='logout':
        session.clear()
        return redirect('/login')
    if kind=='password':
        if not check_password_hash(one('select pw from users where id=?',uid)[0],field('old')) or len(field('pw'))<6:abort(400)
        q('update users set pw=? where id=?',generate_password_hash(field('pw')),uid)
    elif kind=='user' and g.me['role']=='Admin':
        try:adduser(choice('role',roles[1:]))
        except sqlite3.IntegrityError:
            flash('Username already exists or this team already has a lead.')
            return redirect('/team')
        dest='/team'
    elif kind=='project' and g.manager:
        if i and not allowed(i):abort(403)
        track=choice('track',tracks)
        if g.me['role']=='Lead' and track!=g.me['track']:abort(403)
        owner=int(field('owner'))
        team={int(x) for x in request.form.getlist('member')}|{owner}
        for u in team:
            if not one("select 1 from users where id=? and (role='Admin' or (role in ('Lead','Intern') and track=?))",u,track):abort(403)
        data=(field('title'),choice('track',tracks),choice('priority',priorities),date.fromisoformat(field('due')).isoformat(),owner,field('brief',False))
        if i:
            if any(t['u'] not in team for t in q('select u from tasks where p=?',i)):
                flash('Reassign modules before removing their owners.')
                return redirect('/project/'+str(i))
            q('update projects set title=?,track=?,priority=?,due=?,owner=?,brief=? where id=?',*data,i)
            q('delete from members where p=?',i)
        else:
            i=q('insert into projects(title,track,priority,due,owner,brief) values(?,?,?,?,?,?)',*data).lastrowid
            if request.form.get('starter'):
                names=(['Dataset & labels','Model training','Model evaluation','Camera integration'] if data[1]==tracks[0] else ['Conversation flows','Knowledge base','WhatsApp / voice integration','CRM integration'])+['UI','API integration','Security review','Testing','Documentation','Deployment']
                for n in names:q('insert into tasks(p,title,u,state,note,updated) values(?,?,?,?,?,?)',i,n,owner,states[0],'',g.today)
        for u in team:q('insert into members values(?,?)',i,u)
        dest='/project/'+str(i)
    elif kind=='advance':
        t=one('select * from tasks where id=?',i)
        if not t or not allowed(t['p']) or not (g.manager or g.me['role']=='Intern' and uid==t['u']):abort(403)
        state={'To do':'In progress','In progress':'Review','Blocked':'In progress','Review':'Done'}.get(t['state'])
        if not state or state=='Done' and not g.manager:abort(403)
        if q('update tasks set state=?,updated=? where id=? and state=? and u=?',(state),g.today,i,field('previous'),t['u']).rowcount!=1:abort(409)
        q('insert into history(t,u,stamp,state,note) values(?,?,?,?,?)',i,uid,datetime.now(timezone(timedelta(hours=5,minutes=30))).strftime('%d %b %Y, %H:%M'),state,t['note'])
        dest='/board' if request.form.get('origin')=='board' else '/'
    elif kind=='status':
        task=one('select * from tasks where id=?',i)
        if not task or not allowed(task['p']) or not (g.manager or task['u']==uid and g.me['role']=='Intern'):abort(403)
        if not g.manager and (task['state']=='Done' or field('state')=='Done'):abort(403)
        u=int(field('u')) if g.manager else uid
        if not one('select 1 from members where p=? and u=?',task['p'],u):abort(400)
        q('update tasks set u=?,state=?,note=?,updated=?,title=? where id=?',u,choice('state',states),field('note',False),g.today,field('title') if g.manager else task['title'],i)
        if g.manager and 'deadline' in request.form:
            deadline=field('deadline',False)
            q('update tasks set due=? where id=?',date.fromisoformat(deadline).isoformat() if deadline else None,i)
        q('insert into history(t,u,stamp,state,note) values(?,?,?,?,?)',i,uid,datetime.now(timezone(timedelta(hours=5,minutes=30))).strftime('%d %b %Y, %H:%M'),field('state'),field('note',False))
        dest='/project/'+str(task['p'])
        if request.form.get('return_to')=='board':dest='/board'
        if request.form.get('return_to')=='mine':dest='/'
    elif kind=='daily' and g.me['role']=='Intern':
        q('insert or replace into checkins values(?,?,?,?,?)',g.today,uid,field('done'),field('plan'),field('block',False))
        dest='/standup'
    elif kind in ['task','doc','standup'] and allowed(i) and g.me['role']!='Management':
        dest='/project/'+str(i)
        if kind=='standup':
            q('insert or replace into updates values(?,?,?,?,?,?)',g.today,uid,i,field('done'),field('plan'),field('block',False))
            dest='/standup'
        elif kind=='doc':
            url=field('url')
            if urlsplit(url).scheme!='https' or not urlsplit(url).hostname:abort(400)
            q('insert into docs(p,title,url) values(?,?,?)',i,field('title'),url)
        elif g.manager and one('select 1 from members where p=? and u=?',i,field('u')):
            q('insert into tasks(p,title,u,state,note,updated) values(?,?,?,?,?,?)',i,field('title'),field('u'),states[0],'',g.today)
        else:abort(403)
    else:abort(403)
    g.db.commit()
    flash('Saved successfully.')
    return redirect(dest)
@app.get('/')
@app.get('/<page>')
@app.get('/project/<int:pid>')
def view(page='overview',pid=None):
    if pid:page='project'
    if page not in ['overview','projects','project','standup','team','reports','board']:abort(404)
    intern=g.me['role']=='Intern'
    if intern and page=='reports':abort(403)
    users={u['id']:u['name'] for u in q('select id,name from users order by name')}
    people=list(q('select id,name,role,track,login from users order by name'))
    scope=[g.me['track']] if g.me['role'] in ('Lead','Intern') else tracks
    people=[u for u in people if u['role']=='Admin' or u['track'] in scope or (u['role']=='Management' and g.me['role'] in ('Admin','Management'))]
    heads={u['track']:u for u in people if u['role']=='Lead'}
    leads={tr:heads[tr]['name'] if tr in heads else ('Neha' if tr==tracks[1] else 'Vinayak') for tr in scope}
    labels={tr:tr+' — '+leads[tr] for tr in scope}
    assigned={u['id']:('' if u['role']=='Admin' else u['track']) for u in people if u['role']!='Management'}
    projects=[]
    for row in q('select * from projects'):
        p=dict(row)
        i=p['id']
        if g.me['role'] in ('Intern','Lead') and not allowed(i):continue
        p['members']=[r[0] for r in q('select u from members where p=?',i)]
        ts=p['tasks']=list(q('select * from tasks where p=? order by id',i))
        p['done']=sum(t['state']=='Done' for t in ts)
        p['pct']=int(100*p['done']/len(ts)) if ts else 0
        p['blocked']=sum(t['state']=='Blocked' for t in ts)
        p['late']=p['due']<g.today and p['pct']<100
        p['docs']=list(q('select * from docs where p=?',i))
        projects.append(p)
    projects.sort(key=lambda p:(p['pct']==100,not p['late'],priorities.index(p['priority']),p['due']))
    work=[]
    for project in projects:
        for item in project['tasks']:
            if intern and item['u']!=g.me['id']:continue
            work.append(dict(item,project=project['title'],priority=project['priority'],track=project['track'],deadline=item['due'] or project['due'],members=project['members']))
    work.sort(key=lambda t:(t['state']=='Done',t['deadline'],priorities.index(t['priority'])))
    timeline={}
    for event in q('select * from history order by id desc'):
        timeline.setdefault(event['t'],[]).append(event)
    ids={p['id']:p['title'] for p in projects}
    if pid and pid not in ids:abort(404)
    dt=request.args.get('day',g.today) if page=='standup' else g.today
    updates=[r for r in q('select * from updates where day=?',dt) if r['p'] in ids]
    active={u for p in projects if p['pct']<100 for u in p['members']}
    active.update(u['id'] for u in people if u['role']=='Intern')
    ids[0]='General standup'
    updates.extend(r for r in q('select *,0 as p from checkins where day=?',dt) if r['u'] in active)
    if intern:
        active={g.me['id']}
        updates=[r for r in updates if r['u']==g.me['id']]
        mine=[(p,t) for p in projects for t in p['tasks'] if t['u']==g.me['id']]
        mine.sort(key=lambda pair:pair[1]['state']=='Done')
        daily=next((r for r in updates if not r['p']),None)
    submitted={r['u'] for r in updates}
    roster=[u for u in people if u['role']=='Intern' and (not intern or u['id']==g.me['id'])]
    waiting=[u for u in roster if u['id'] not in submitted]
    today=date.fromisoformat(g.today)
    stamp=today.strftime('%A, %d %B %Y')
    days=[(today-timedelta(days=n)).isoformat() for n in reversed(range(7))]
    attendance={(r['u'],r['day']) for r in q('select u,day from checkins where day>=? union select u,day from updates where day>=?',days[0],days[0])}
    upcoming=[t for t in work if t['state']!='Done' and t['deadline']<=(today+timedelta(days=7)).isoformat()]
    return render_template('main.html',**locals(),p0=next((p for p in projects if p['id']==pid),None),tracks=tracks,states=states,roles=roles,priorities=priorities)
if __name__=='__main__':app.run(host='127.0.0.1',port=5178,debug=False)
