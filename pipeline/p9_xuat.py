"""Step 12. Write the tables in data/ (no addresses). Copy the output of WORK_DIR/release4 to data/."""
import os,pickle,pandas as pd,numpy as np,params as P
from p8_mo_phong import phat_lai,INF
TEN={'kp':'period1','xn':'period2','m3':'period3'}[P.KY]; W=f'{P.OUT}/work'; OD=f'{P.OUT}/release4'; os.makedirs(OD,exist_ok=True)
R=pd.read_parquet(f'{W}/p8_ket.parquet'); C=pd.read_parquet(f'{W}/p6_ca.parquet')[['token','src','imm_e1h','imm_e30d']]
L=pickle.load(open(f'{W}/p8_ca.pkl','rb')); r24=pd.DataFrame([(x['token'],x['src'],phat_lai(x['ev'],x['mk'],lambda b:INF,86400.)) for x in L],columns=['token','src','rec_e24h'])
X=R.merge(C,on=['token','src'],validate='1:1').merge(r24,on=['token','src'],validate='1:1'); assert len(X)==len(R)
if P.KY=='m3':
    old=set()
    for f in('','/xn'): old|=set('|'.join(pd.read_parquet(f'{P.ROOT17}{f}/work/p8_ca_spender.parquet').SS).split('|'))
    X['spender_seen_before']=X.S.isin(old).astype(int)
X['spender_group']=X.S.rank(method='dense').astype(int)
N={'obs':'loss_recorded','signed':'signed_share','none':'loss_none','k1_F0':'loss_cap','k2_F0':'loss_cap_double','imm_e1h':'loss_expiry_1h','e24h':'loss_expiry_24h','e7d':'loss_expiry_7d','imm_e30d':'loss_expiry_30d'}
for k in(1.25,1.5,1.75,2.5,3,4): N[f'k{k}_F0']=f'loss_cap_x{k}'
N.update({'k1_F100':'loss_cap_floor100','k2_F100':'loss_cap_double_floor100','k2+e7d':'loss_cap_double_and_expiry_7d'})
E={'none':'none','k1':'cap','k2':'cap_double','e24h':'expiry_24h','e7d':'expiry_7d'}
for k,v in E.items():
    N['del_'+({'e24h':'Ke24h','e7d':'Ke7d'}.get(k,k))]=f'loss_{v}_delayed'
    if k[0]=='e': N['del_'+k]=f'loss_{v}_delayed_unaware'
    if k!='none': N['rec_'+k]=f'loss_{v}_recorded'
    N['h30_'+k]=f'loss_{v}_30days'; N['tat_'+k]=f'loss_{v}_requested'; N['no_'+k]=f'loss_{v}_linked'
X=X.rename(columns=N); X=X[['token','spender_group']+(['spender_seen_before'] if P.KY=='m3' else [])+list(N.values())].sort_values(['spender_group','loss_recorded','token']).reset_index(drop=True)
X.insert(0,'case_id',range(1,len(X)+1)); X.to_csv(f'{OD}/cases_{TEN}.csv',index=False,float_format='%.12g')
V=pd.read_parquet(f'{W}/p6_vi.parquet').sort_index(); m=set(pd.read_parquet(f'{W}/p6_dung.parquet',columns=['o','mau400']).query('mau400').o); v=pd.read_parquet(f'{W}/p8_vi.parquet')
B={'n':'uses','k1_F0':'reapprovals_cap','k2_F0':'reapprovals_cap_double','dau_k1_F0':'reapprovals_cap_first_use','e1h':'reapprovals_expiry_1h','e24h':'reapprovals_expiry_24h','e7d':'reapprovals_expiry_7d','e30d':'reapprovals_expiry_30d'}
for k in(1.25,1.5,1.75,2.5,3,4): B[f'k{k}_F0']=f'reapprovals_cap_x{k}'
T=v.groupby('o')[list(B)].sum().rename(columns=B).reindex(V.index); assert (T.uses==V.n).all() and (T.reapprovals_cap==V.cap).all() and (T.reapprovals_cap_double==V.cap_x2).all() and (T.reapprovals_expiry_7d==V['cd_7d']).all()
T['reapprovals_idle_expiry_7d']=V['idle_7d']
def them(z,duoi,them_cot):
    B2={k:B[k] for k in('n','k1_F0','k2_F0','dau_k1_F0','e1h','e24h','e7d')}; B2.update(them_cot); G=z.groupby('o')[list(B2)].sum().rename(columns={a:b+duoi for a,b in B2.items()}); return G.reindex(V.index).fillna(0)
F={'k1_F100':'reapprovals_cap_floor100','k2_F100':'reapprovals_cap_double_floor100'}; Z={'res_k1_F0':'resets_cap','res_k2_F0':'resets_cap_double'}
T=pd.concat([T,them(v[v.sym!='khac'],'_four_tokens',F),them(v[v.sym=='USDT'],'_usdt',{**F,**Z,'res_k2_F100':'resets_cap_double_floor100'})],axis=1).astype(int)
N10=pd.read_parquet(f'{W}/p10_vi.parquet').reindex(T.index); assert N10.notna().all().all(); T=pd.concat([T,N10.astype(int)],axis=1)
T.insert(0,'in_registered_sample',[int(o in m) for o in T.index]); T=T.sample(frac=1,random_state=P.SEED).reset_index(drop=True); T.insert(0,'wallet_id',range(1,len(T)+1)); T.to_csv(f'{OD}/wallets_{TEN}.csv',index=False)
print(P.KY,len(X),len(T))
