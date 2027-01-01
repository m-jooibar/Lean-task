"""Read local Codex rollout usage without exposing conversation content."""
import json
from pathlib import Path
from datetime import datetime, timezone

def timestamp(value):
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        return dt.astimezone(timezone.utc)
    except (ValueError,TypeError,AttributeError):
        return None

class UsageReader:
    def __init__(self,home):
        self.home=Path(home).expanduser()
        self.cache={}

    def scan(self):
        files={}
        for folder in ('sessions','archived_sessions'):
            for path in (self.home/folder).rglob('rollout-*.jsonl'):
                try:
                    stat=path.stat()
                    files[path]=(stat.st_mtime_ns,stat.st_size)
                except OSError: pass
        for path in list(self.cache):
            if path not in files: del self.cache[path]
        for path,stamp in files.items():
            if path not in self.cache or self.cache[path][0]!=stamp:
                self.cache[path]=(stamp,self.read(path))
        unique={}
        for path,(stamp,record) in self.cache.items():
            key=record['id'] or path.name
            if key not in unique or stamp>unique[key][0]:
                unique[key]=(stamp,record)
        daily={}; models={}; daily_models={}; limits=None; latest=None; sessions=0
        for _,record in unique.values():
            if record['samples']: sessions+=1
            for day,model,usage in record['samples']:
                day_models=daily_models.setdefault(day,{})
                for target,key in ((daily,day),(models,model),(day_models,model)):
                    row=target.setdefault(key,dict(input=0,cached=0,output=0,total=0))
                    for k,v in usage.items():row[k]+=v
            if record['limits'] and (latest is None or record['limit_time']>latest):
                latest=record['limit_time'];limits=record['limits']
        totals={k:sum(r[k] for r in daily.values()) for k in ('input','cached','output','total')}
        return dict(available=self.home.is_dir(),sessions=sessions,totals=totals,
                    daily=[dict(day=k,**v) for k,v in sorted(daily.items())],
                    models=[dict(model=k,**v) for k,v in sorted(models.items())],
                    daily_models=daily_models,limits=limits,limit_time=latest)

    @staticmethod
    def read(path):
        record=dict(id=None,samples=[],limits=None,limit_time=None)
        model='unknown'; previous={}
        try:
            with path.open(encoding='utf-8') as stream:
                for line in stream:
                    try:
                        obj=json.loads(line); p=obj.get('payload') or {}
                        if not isinstance(p,dict):continue
                        if obj.get('type')=='session_meta':
                            record['id']=p.get('id')
                        if obj.get('type')=='turn_context' and isinstance(p.get('model'),str):
                            model=p['model']
                        if p.get('type')!='token_count':continue
                        dt=timestamp(obj.get('timestamp'))
                        if not dt:continue
                        rate=p.get('rate_limits')
                        if isinstance(rate,dict) and any(isinstance(rate.get(k),dict) for k in ('primary','secondary')):
                            stamp=dt.isoformat()
                            if not record['limit_time'] or stamp>=record['limit_time']:
                                record['limit_time']=stamp
                                record['limits']={k:{field:rate[k].get(field) for field in ('used_percent','window_minutes','resets_at')}
                                                  for k in ('primary','secondary') if isinstance(rate.get(k),dict)}
                        info=p.get('info') or {}
                        usage=info.get('total_token_usage')
                        if not isinstance(usage,dict):continue
                        keys=('input_tokens','cached_input_tokens','output_tokens','total_tokens')
                        current={k:usage[k] for k in keys if isinstance(usage.get(k),int) and usage[k]>=0}
                        if 'input_tokens' not in current:continue
                        # Cumulative counters may repeat on rate-limit events.
                        reset=current.get('total_tokens',0)<previous.get('total_tokens',0) or current['input_tokens']<previous.get('input_tokens',0)
                        if reset:previous={}
                        delta={k:max(0,v-previous.get(k,0)) for k,v in current.items()}
                        previous=current
                        values=dict(input=delta.get('input_tokens',0),cached=delta.get('cached_input_tokens',0),
                                    output=delta.get('output_tokens',0),total=delta.get('total_tokens',0))
                        if any(values.values()):record['samples'].append((dt.date().isoformat(),model,values))
                    except (ValueError,TypeError,AttributeError):continue
        except (OSError,UnicodeError):pass
        return record
