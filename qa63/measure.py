import json,re,sys
s=open('obs.log').read()
t=float(re.search(r'PLAY_AT ([\d.]+)',s)[1])
a=json.load(open('hdslice.json'))
values=[(round((u-t)*1000,1),v) for u,v in a if v]
print('PLAY',t,'raw',len(a),'active',len(values),'first',values[:4],'last',values[-3:],'black tail',round((a[-1][0]-t)*1000-values[-1][0]))
print('pre',sum(u<t for u,v in a),'pre active',sum(u<t and v!=0 for u,v in a))
assert any(u<t for u,v in a) and all(v==0 for u,v in a if u<t)
assert a[-1][1]==0 and a[-1][0]>t+values[-1][0]/1000+.3
assert values[0][0]<200, 'PLAY to first active sample exceeded target'
