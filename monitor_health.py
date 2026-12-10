"""Offline schedule evidence assessment. No API, no provisioning."""
from datetime import datetime, timedelta

NAME = 'OCI Capacity Monitor (read only)'

def assess(rows, now, start, *, complete=False):
    if now.tzinfo is None or start.tzinfo is None:
        raise ValueError('timezone required')
    if not start <= now < start+timedelta(days=14):
        return {'status':'WINDOW_CLOSED','runs':0}
    seen={}
    for r in rows:
        if r.get('name')!=NAME or r.get('event')!='schedule':
            continue
        try:
            t=datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))
            if t.tzinfo is None or t>now: raise ValueError()
            if t<start: continue
            entry=(t,r.get('status'),r.get('conclusion'))
            if r['id'] in seen and seen[r['id']]!=entry: raise ValueError()
            seen[r['id']]=entry
        except (ValueError,TypeError,KeyError,AttributeError):
            return {'status':'HISTORY_INVALID','runs':len(seen)}
    result={'runs':len(seen),'history_complete':complete is True}
    if complete is not True: return dict(result,status='HISTORY_INCOMPLETE')
    if any(s=='completed' and c not in ('success','skipped') for _,s,c in seen.values()):
        return dict(result,status='CIRCUIT_REVIEW_REQUIRED')
    times=sorted(t for t,_,_ in seen.values())
    if not times:
        return dict(result,status='SCHEDULE_STALE' if now-start>timedelta(minutes=90) else 'AWAITING_SCHEDULE')
    gap=now-times[-1]
    largest=max([times[0]-start,gap]+[b-a for a,b in zip(times,times[1:])])
    status='SCHEDULE_STALE' if gap>timedelta(minutes=90) else ('SCHEDULE_GAPS_OBSERVED' if largest>timedelta(minutes=90) else 'RECENT_SCHEDULE_OBSERVED')
    return dict(result,status=status,last_schedule=times[-1].isoformat(),age_minutes=int(gap.total_seconds()//60),largest_gap_minutes=int(largest.total_seconds()//60))
