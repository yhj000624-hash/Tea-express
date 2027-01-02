"""ORS foot-walking pilot collector: local review CSV only, never writes SQLite.

Default is a no-network plan. Explicit --live performs at most --limit new
requests (default 1). Existing reviewed/failed rows are not retried. API key
is read from environment/.env and is never printed. No geometry is persisted.
"""

import argparse
import csv
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ENDPOINT = 'https://api.heigit.org/openrouteservice/v2/directions/foot-walking/geojson'
ATTRIBUTION = '© openrouteservice by HeiGIT | Data from OpenStreetMap'
FIELDS = ('tea_house_id','name_ko','destination_content_id','destination_name','candidate_type',
          'origin_latitude','origin_longitude','destination_latitude','destination_longitude',
          'straight_line_m','requested_at','provider','profile','endpoint','http_status',
          'provider_error_code','route_status','walking_distance_m','walking_duration_s',
          'origin_snap_m','destination_snap_m','start_end_access_status','provider_graph_date',
          'attribution','usage_review_status')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def distance(a, b):
    p, q, u, v = map(math.radians, (*a, *b))
    z = math.sin((u-p)/2)**2 + math.cos(p)*math.cos(u)*math.sin((v-q)/2)**2
    return 6371000 * 2 * math.asin(math.sqrt(min(1, max(0, z))))


def coords(row):
    origin = (float(row['origin_latitude']), float(row['origin_longitude']))
    dest = (float(row['destination_latitude']), float(row['destination_longitude']))
    if not all(37.3 < x[0] < 37.8 and 126.7 < x[1] < 127.3 for x in (origin,dest)):
        raise ValueError('Coordinates outside expected Seoul bounds')
    return origin,dest


def key(row):
    return row['tea_house_id'],row['destination_content_id']


def read_queue(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows or len({key(r) for r in rows}) != len(rows):
        raise ValueError('Empty or duplicate queue')
    for r in rows:
        if r['review_status'] != 'nearby_candidate_review' or r['route_status'] != 'not_checked':
            raise ValueError('Unexpected queue status; do not route same-building cases')
        coords(r)
    return rows


def parse_geojson(data, row):
    f = data['features'][0]
    if f['geometry']['type'] != 'LineString':
        raise ValueError('Expected LineString')
    points = f['geometry']['coordinates']
    if len(points) < 2:
        raise ValueError('Too few route points')
    origin,dest = coords(row)
    start,end = (float(points[0][1]),float(points[0][0])),(float(points[-1][1]),float(points[-1][0]))
    if not all(37.3 < p[0] < 37.8 and 126.7 < p[1] < 127.3 for p in (start,end)):
        raise ValueError('Returned endpoints outside Seoul bounds')
    summary=f['properties']['summary']
    meters,seconds=float(summary['distance']),float(summary['duration'])
    if not all(math.isfinite(x) and x > 0 for x in (meters,seconds)):
        raise ValueError('Nonpositive or nonfinite route metric')
    s1,s2=distance(origin,start),distance(dest,end)
    # 50m is an exploratory endpoint-shift threshold, not a proof of entry.
    status='route_returned_review' if max(s1,s2) <= 50 else 'snap_distance_review'
    meta=data.get('metadata') or {}
    return {'route_status': status, 'walking_distance_m':round(meters,1),
            'walking_duration_s':round(seconds,1), 'origin_snap_m':round(s1,1),
            'destination_snap_m':round(s2,1), 'provider_graph_date':(meta.get('engine') or {}).get('graph_date','')}


def one(row, api_key):
    import requests
    origin,dest=coords(row)
    result={k:row[k] for k in first_fields()}
    result.update({'requested_at':now(),'provider':'openrouteservice_by_heigit','profile':'foot-walking',
                   'endpoint':ENDPOINT,'start_end_access_status':'entrances_unverified',
                   'attribution':ATTRIBUTION,'usage_review_status':'local_staging_pending_review'})
    try:
        resp=requests.post(ENDPOINT,headers={'Authorization':api_key,'Accept':'application/geo+json'},
                           json={'coordinates':[[origin[1],origin[0]],[dest[1],dest[0]]], 'instructions':False,'units':'m'},
                           timeout=40,allow_redirects=False)
    except requests.RequestException:
        result['route_status']='network_error_review'
        return result
    result['http_status']=resp.status_code
    if resp.status_code != 200:
        result['route_status']='http_error_review'
        try:
            code=resp.json().get('error',{}).get('code')
            if isinstance(code,int): result['provider_error_code']=code
        except (ValueError,TypeError,AttributeError):
            pass
        return result
    try:
        result.update(parse_geojson(resp.json(),row))
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,OverflowError):
        result['route_status']='invalid_response_review'
    return result


def first_fields():
    return FIELDS[:10]


def self_test(row):
    origin,dest=coords(row)
    mock={'features':[{'geometry':{'type':'LineString','coordinates':[[origin[1],origin[0]],[dest[1],dest[0]]]},
                       'properties':{'summary':{'distance':1000,'duration':720}}}], 'metadata':{'engine':{'graph_date':'mock'}}}
    result=parse_geojson(mock,row)
    assert result['route_status']=='route_returned_review' and result['origin_snap_m']==0 and result['destination_snap_m']==0
    mock['features'][0]['geometry']['coordinates'][0][1]+=0.001
    assert parse_geojson(mock,row)['route_status']=='snap_distance_review'
    print('Mock response / endpoint shift: PASS (no API calls)')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--queue',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--limit',type=int,default=1)
    p.add_argument('--live',action='store_true')
    a=p.parse_args()
    if not 1<=a.limit<=37: p.error('limit must be 1..37')
    rows=read_queue(a.queue.resolve(strict=True))
    if a.output.resolve()==a.queue.resolve(): p.error('output must differ from queue')
    lookup={key(r):r for r in rows}
    seen=set()
    if a.output.exists():
        with a.output.open(encoding='utf-8-sig',newline='') as stream:
            reader=csv.DictReader(stream)
            if tuple(reader.fieldnames or ())!=FIELDS: raise RuntimeError('Unexpected checkpoint schema')
            for r in reader:
                k=key(r)
                if k in seen or k not in lookup or any(r[f]!=lookup[k][f] for f in first_fields()):
                    raise RuntimeError('Checkpoint differs from queue')
                seen.add(k)
    pending=[r for r in rows if key(r) not in seen][:a.limit]
    self_test(rows[0])
    print('Queue:',len(rows),'Already attempted:',len(seen),'Planned requests:',len(pending))
    for row in pending: print('Planned:',row['name_ko'],'->',row['destination_name'])
    if not a.live or not pending:
        print('No API calls. No DB changes.')
        return
    from dotenv import load_dotenv
    load_dotenv(a.repo.resolve(strict=True)/'.env')
    token=(os.getenv('ORS_API_KEY') or '').strip()
    if not token: raise SystemExit('ORS_API_KEY missing; no request made')
    new=not a.output.exists()
    with a.output.open('x' if new else 'a',encoding='utf-8-sig' if new else 'utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=FIELDS)
        if new: writer.writeheader()
        for i,row in enumerate(pending):
            result=one(row,token)
            writer.writerow(result); stream.flush()
            print(row['name_ko'],'->',row['destination_name'],'HTTP',result.get('http_status','none'),
                  'status',result['route_status'],'walking_m',result.get('walking_distance_m','unknown'),
                  'duration_s',result.get('walking_duration_s','unknown'),
                  'snap_m',result.get('origin_snap_m','unknown'),result.get('destination_snap_m','unknown'))
            # Stop rather than consuming quota after a provider/transport failure.
            if result['route_status'] not in {'route_returned_review','snap_distance_review'}: break
            if i+1<len(pending): time.sleep(2)
    print('Staging CSV only; entrances/access/currentness and reuse conditions not approved.')
    print('No database changes.')


if __name__=='__main__':
    main()
