from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
p=Path('results');r=pd.read_csv(p/'risk_results.csv')
a=r.pivot(index='regime',columns='policy',values='mean_shortfall')
a.index=['2008-inspired','2020-inspired','2022-inspired']
ax=a[['equal','exposure_proportional','cvar_optimized']].plot.bar(figsize=(9,4.8),rot=0)
ax.set_ylabel('Mean unfunded cash (synthetic units)');ax.set_xlabel('');ax.set_title('Held-out liquidity stress: equal budget, 10,000 paths per regime');ax.legend(['Equal reserves','Exposure proportional','CVaR optimized'],frameon=False);ax.figure.tight_layout();ax.figure.savefig(p/'stress_comparison.png',dpi=170);plt.close(ax.figure)
