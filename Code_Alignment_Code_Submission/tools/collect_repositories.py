#!/usr/bin/env python3
"""Collect GitHub repository metadata, for *future screening*, not benchmark answers.

Uses the public GitHub REST search endpoint. Requires network access; no requests
are made on import. API results are deduplicated and saved with retrieval time.
This program does NOT turn a repository into a validated documentation task.
"""
from __future__ import annotations
import argparse,csv,datetime,json,os,time,urllib.parse,urllib.request
from pathlib import Path

FIELDS = ('full_name','html_url','language','stargazers_count','size','default_branch','license','pushed_at','retrieved_utc')

def flatten(item, timestamp):
    lic = item.get('license') or {}
    return {
        'full_name': item.get('full_name',''),
        'html_url': item.get('html_url',''),
        'language': item.get('language',''),
        'stargazers_count': item.get('stargazers_count',''),
        'size': item.get('size',''),
        'default_branch': item.get('default_branch',''),
        'license': lic.get('spdx_id') or lic.get('key',''),
        'pushed_at': item.get('pushed_at',''),
        'retrieved_utc': timestamp,
    }

def fetch_page(query, page, per_page, token=None):
    params=urllib.parse.urlencode({'q':query,'page':page,'per_page':per_page,'sort':'updated','order':'desc'})
    url='https://api.github.com/search/repositories?'+params
    hdr={'Accept':'application/vnd.github+json','User-Agent':'doc-alignment-research/1.0','X-GitHub-Api-Version':'2022-11-28'}
    if token: hdr['Authorization']='Bearer '+token
    request=urllib.request.Request(url,headers=hdr)
    with urllib.request.urlopen(request,timeout=25) as resp:
        body=json.load(resp)
        if not isinstance(body.get('items'),list):raise ValueError('Unexpected GitHub response: missing items')
        return body['items']

def collect(count=150,language='Python',min_stars=100,token=None):
    if not 1 <= count <= 200:raise ValueError('count must be between 1 and 200')
    query=f'language:{language} stars:>={min_stars} archived:false fork:false'
    seen=set(); rows=[]; page=1
    stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
    while len(rows)<count and page<=10:
        batch=fetch_page(query,page,min(100,count),token)
        if not batch:break
        for item in batch:
            flat=flatten(item,stamp)
            if not flat['full_name'] or flat['full_name'] in seen:continue
            seen.add(flat['full_name']); rows.append(flat)
            if len(rows)>=count:break
        page+=1
        if len(rows)<count:time.sleep(1.0)  # respect API quotas; search cap 1000 results
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--count',type=int,default=150)
    p.add_argument('--language',default='Python')
    p.add_argument('--min-stars',type=int,default=100)
    p.add_argument('--output',type=Path,default=Path('benchmark/repository_candidates.csv'))
    a=p.parse_args()
    rows=collect(a.count,a.language,a.min_stars,os.environ.get('GITHUB_TOKEN'))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader();w.writerows(rows)
    print(f'Collected {len(rows)} distinct candidate repositories into {a.output}. These are candidates, not validated benchmark cases.')

if __name__=='__main__':main()
