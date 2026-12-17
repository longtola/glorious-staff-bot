import sqlite3, unittest
from bot import Bot
class FakeAPI:
    def __init__(self): self.calls=[]
    def call(self,method,**kwargs): self.calls.append((method,kwargs)); return True
class TestBot(unittest.TestCase):
    def test_bilingual_flow(self):
        db=sqlite3.connect(':memory:'); api=FakeAPI(); b=Bot(api,db)
        b.set('owner',1); b.set('botname','testbot'); b.join(2,b.setting('staff_code'),'Dara'); b.join(3,b.setting('staff_code'),'Sokha')
        def callback(uid,data): b.callback({'id':'q','from':{'id':uid},'message':{'chat':{'type':'private'}},'data':data})
        callback(3,'lang:en'); self.assertEqual(b.tr(3,'English','ខ្មែរ'),'English')
        b.create(1,'ចែករំលែកការផ្សព្វផ្សាយ',True)
        msgs=[x for m,x in api.calls if m=='sendMessage']
        self.assertTrue(any(x['chat_id']==2 and 'កិច្ចការ #1' in x['text'] for x in msgs))
        self.assertTrue(any(x['chat_id']==3 and 'Task #1' in x['text'] for x in msgs))
        b.complete(2,1); self.assertEqual(b.assignment(2,1)['status'],'pending')
        callback(2,'proof:1'); b.message({'chat':{'type':'private'},'from':{'id':2},'photo':[{'file_id':'abc'}]})
        self.assertEqual(b.assignment(2,1)['status'],'done'); self.assertEqual(b.assignment(3,1)['status'],'pending')
        self.assertTrue(any(m=='sendPhoto' and x['chat_id']==1 and x['photo']=='abc' and 'ភស្តុតាង' in x['caption'] for m,x in api.calls))
        b.report(1,1); self.assertIn('មិនទាន់បញ្ចប់',api.calls[-1][1]['text'])
        callback(1,'lang:en'); b.report(1,1); self.assertIn('Done: 1 | ⏳ Pending: 1',api.calls[-1][1]['text'])
        self.assertEqual(Bot(api,db).tr(3,'English','ខ្មែរ'),'English')
if __name__=='__main__': unittest.main()
