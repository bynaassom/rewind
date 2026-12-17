from console import *
def init():
        c=Catalog(DATA/'catalog.db')
        if not c.db.execute('SELECT 1 FROM event').fetchone():
            with c.db:
                c.db.execute("INSERT INTO event VALUES(1,'Bancada')")
                for i,title in enumerate(['Ana × Bruna','Carlos × Diego'],1):
                    c.db.execute('INSERT INTO fight VALUES(?,1,?)',(i,title))
                    for n in range(1,4):
                        c.db.execute('INSERT INTO round(fight_id,number) VALUES(?,?)',(i,n))
                c.db.execute("INSERT INTO sequence VALUES(1,'Resumo')")
        c.close()
