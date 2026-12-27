"""Regression tests for optional authentication. Never reads real account data."""
from pathlib import Path
import tempfile
from unittest.mock import patch
import media as m

with tempfile.TemporaryDirectory() as d:
    source=Path(d)/'example.txt'
    source.write_text('# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tDEMO\tplaceholder\n.other.invalid\tTRUE\t/\tTRUE\t0\ttest\texcluded\n')
    initial=source.read_bytes()
    job=m.Job(cookie_file=source)
    jars=[]
    def simulate(cmd,*args):
        p=Path(cmd[cmd.index('--cookies')+1])
        jars.append(p)
        assert p!=source and 'placeholder' in p.read_text() and 'excluded' not in p.read_text()
        p.write_text('modified')
        return b'{"title":"demo"}'
    with patch.object(job,'run',side_effect=simulate):
        assert m.parse(job,'https://youtu.be/DEMO_VIDEO_')['title']=='demo'
        m.youtube(job,['--load-info-json','demo.json'])
    assert source.read_bytes()==initial and len(jars)==2 and all(not p.exists() for p in jars)
    source.write_text('invalid')
    try: m.youtube(job,[])
    except ValueError: pass
    else: raise AssertionError('invalid file accepted')
    with patch.object(m.Job,'run',return_value=b'{}') as run:
        m.parse(m.Job(),'https://youtu.be/DEMO_VIDEO_')
        assert '--cookies' not in run.call_args.args[0]
print('AUTH PASS')
