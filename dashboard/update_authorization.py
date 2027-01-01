"""Owner-only authorization for the official update command."""
OWNER_PUBLIC_KEY = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIIEeyg+MtkJK+H0FqUPj6JE7p3Fw46eb9lpL7FqytwNx'

import os,secrets,shutil,stat,subprocess,tempfile
from pathlib import Path

KEY_PATH=Path.home()/'.lean-task/owner/update-signing-key'
NAMESPACE='lean-task-update'

def authorized(action='install'):
    """Verify possession of the owner's private key without copying or exporting it."""
    if action not in ('install','rollback','notice','status'):return False
    try:
        if not shutil.which('ssh-keygen') or KEY_PATH.is_symlink() or not KEY_PATH.is_file():return False
        if os.name!='nt':
            st=KEY_PATH.stat()
            if st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)&0o077:return False
        challenge=('lean-task-owner-v1:'+action+':'+secrets.token_hex(32)).encode()
        env=dict(os.environ,SSH_ASKPASS_REQUIRE='never',SSH_ASKPASS='')
        signed=subprocess.run(['ssh-keygen','-Y','sign','-f',str(KEY_PATH),'-n',NAMESPACE],
            input=challenge,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,timeout=8)
        if signed.returncode or not signed.stdout.startswith(b'-----BEGIN SSH SIGNATURE-----'):return False
        with tempfile.TemporaryDirectory(prefix='lean-task-auth-') as tmp:
            folder=Path(tmp);allowed=folder/'allowed';signature=folder/'signature'
            allowed.write_text('lean-task-owner '+OWNER_PUBLIC_KEY+'\n',encoding='utf8')
            signature.write_bytes(signed.stdout)
            verified=subprocess.run(['ssh-keygen','-Y','verify','-f',str(allowed),'-I','lean-task-owner',
                '-n',NAMESPACE,'-s',str(signature)],input=challenge,stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,env=env,timeout=8)
            return verified.returncode==0
    except (OSError,subprocess.SubprocessError):return False

def require_owner(action):
    if not authorized(action):
        raise PermissionError('Owner authorization is required. Contact the Lean Task owner.')
