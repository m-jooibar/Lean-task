"""Codex UserPromptSubmit hook. Does not log prompt content."""
import hashlib,json,sys,time
from pathlib import Path
from dashboard_control import automatic,ensure,URL

def main():
    try:
        data=json.load(sys.stdin)
        prompt=data.get('prompt','')
        if not isinstance(prompt,str) or any(x.strip().casefold()=='skip lean-task' for x in prompt.splitlines()):
            return
        if data.get('agent_id') or data.get('agent_type') or not automatic():return
        session=data.get('session_id')
        if not isinstance(session,str) or not session:return
        folder=Path.home()/'.lean-task'/'dashboard-sessions'
        folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        marker=folder/hashlib.sha256(session.encode()).hexdigest()
        # Atomic claim prevents concurrent prompts from opening duplicate tabs.
        try:
            with marker.open('x') as f:f.write(str(int(time.time())))
        except FileExistsError:return
        try:ensure()
        except (OSError,RuntimeError):
            marker.unlink(missing_ok=True);return
        print(json.dumps({'hookSpecificOutput':{'hookEventName':'UserPromptSubmit',
          'additionalContext':'Lean Task dashboard is ready at '+URL+'#commands. Open it once using the available in-app browser; if unavailable, show the URL or use dashboard_control.py open --browser. Do not open duplicate tabs.'}}))
    except (ValueError,OSError,TypeError):
        return
if __name__=='__main__':main()
