import ast,csv
rows=[]
for s in open('final_contacts.txt'):
 a=ast.literal_eval(s)
 if len(a)!=5: continue
 ref,n,net,board,part=a
 cu=[x for x in board if x not in ['TOP_t_fill','Domain']]
 tip=[x for x in part if x!='Domain']
 rows.append([ref,n,net,' '.join(cu),' '.join(tip)])
with open('pin_check.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['Ref','Pin','Allegro net','HFSS at 1.025 mm','HFSS at 1.047 mm'])
 w.writerows(sorted(rows,key=lambda r:(r[0],int(r[1]))))
for ref in ['J15','J20','J21']:
 s=[r for r in rows if r[0]==ref and r[2].startswith(('D1_','CL'))]
 print(ref,len(s),len(set(r[3] for r in s)),[r for r in s if not r[4] or not r[3] or r[3]=='TOP_L1'])
print('GND',sum(r[2]=='GND' and r[3]=='TOP_L1' and bool(r[4]) for r in rows))
