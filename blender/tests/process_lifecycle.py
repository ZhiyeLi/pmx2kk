"""Windows process ownership regressions. No installed game is started or killed."""
import ctypes,json,os,subprocess,sys,tempfile,time,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'pmx2kk_export'
sys.path[:0]=[str(ROOT),str(ROOT/'setup')]
from common import launch_owned_process,stop_process,release_process_job
from owned_player import kernel_api,creation_time,record_player,recover_player
from process_guard import SetupGate
from worker import measure_player


def alive(pid):
    k=kernel_api();h=k.OpenProcess(0x100000,False,pid)
    if not h:return False
    try:return k.WaitForSingleObject(h,0)==0x102
    finally:k.CloseHandle(h)


def wait_file(path,timeout=10):
    end=time.monotonic()+timeout
    while not path.exists():
        if time.monotonic()>end:raise TimeoutError(path)
        time.sleep(.05)


class ProcessLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='pmx2kk-process-test-');cls.root=Path(cls.temp.name)
        cs=cls.root/'Fixture.cs'
        cs.write_text('''using System;using System.IO;using System.Threading;using System.Runtime.InteropServices;
class Fixture {
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int MessageBox(IntPtr h,string text,string title,int type);
 static void Main(){
  string mode=Environment.GetEnvironmentVariable("PMX_TEST_MODE"), output=Environment.GetEnvironmentVariable("PMX_TEST_OUTPUT");
  if(mode=="early")Environment.Exit(7);
  if(mode=="error")File.WriteAllText(Path.Combine(output,"error.txt"),"injected probe failure");
  if(mode=="success" || mode=="hang")File.WriteAllText(Path.Combine(output,"done.txt"),"ready");
  if(mode=="success")return;
  if(mode=="popup")MessageBox(IntPtr.Zero,"Player is already running","Fatal error",0);
  Thread.Sleep(Timeout.Infinite);
 }
}''',encoding='utf8')
        cls.exe=cls.root/'Fixture.exe'
        csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        subprocess.run([str(csc),'/nologo','/target:winexe','/out:'+str(cls.exe),str(cs)],check=True,capture_output=True)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def workspace(self):
        folder=self.root/self._testMethodName;folder.mkdir();shadow=folder/'calibration-game';shadow.mkdir()
        (shadow/'Koikatu.exe').write_bytes(self.exe.read_bytes())
        measurements=folder/'measurements';measurements.mkdir()
        return folder,shadow,measurements

    def measure(self,mode,error=None):
        folder,shadow,data=self.workspace()
        env=dict(os.environ,PMX_TEST_MODE=mode,PMX_TEST_OUTPUT=str(data))
        run=lambda:measure_player(shadow,folder,data,'Koikatu.exe','fixture','done.txt',env,lambda *a:None,timeout=.3,exit_timeout=.2)
        if error:
            with self.assertRaises(error):run()
        else:run()
        events=[json.loads(s) for s in (folder/'process-events.jsonl').read_text().splitlines()]
        self.assertEqual(events[-1]['event'],'exit_confirmed')
        self.assertFalse(alive(events[0]['pid']))
        self.assertFalse((folder/'owned-player.json').exists())
        return events

    def test_success_waits_for_exit(self):self.assertTrue(self.measure('success')[-1]['graceful'])
    def test_marker_without_exit_is_reaped(self):
        events=self.measure('hang');self.assertTrue(any(x['event']=='exit_timeout' for x in events))
    def test_probe_error_reaps_player(self):self.measure('error',RuntimeError)
    def test_early_exit_reaps_player(self):self.measure('early',RuntimeError)
    def test_timeout_reaps_player(self):self.measure('timeout',TimeoutError)
    def test_native_conflict_popup_is_closed(self):self.measure('popup',RuntimeError)

    def test_completed_worker_with_live_child_is_drained(self):
        pidfile=self.root/'grandchild.json'
        code="import subprocess,sys,json;from pathlib import Path;p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);Path(sys.argv[1]).write_text(json.dumps(p.pid))"
        process=launch_owned_process([sys.executable,'-c',code,str(pidfile)],creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            process.wait(timeout=10);child=json.loads(pidfile.read_text());self.assertTrue(alive(child))
            stop_process(process);self.assertFalse(alive(child))
        finally:release_process_job(process)

    def test_crashed_owner_reaps_child(self):
        pidfile=self.root/'crash-child.json'
        code="import sys,json,time;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from common import launch_owned_process;p=launch_owned_process([sys.executable,'-c','import time;time.sleep(60)']);Path(sys.argv[2]).write_text(json.dumps(p.pid));time.sleep(60)"
        owner=subprocess.Popen([sys.executable,'-c',code,str(ROOT),str(pidfile)],creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            wait_file(pidfile);child=json.loads(pidfile.read_text());self.assertTrue(alive(child))
            owner.kill();owner.wait(timeout=10)
            end=time.monotonic()+5
            while alive(child) and time.monotonic()<end:time.sleep(.05)
            self.assertFalse(alive(child))
        finally:
            if owner.poll() is None:owner.kill();owner.wait(timeout=10)

    def test_recorded_private_orphan_recovered(self):
        folder,shadow,data=self.workspace()
        p=subprocess.Popen([str(shadow/'Koikatu.exe')],env=dict(os.environ,PMX_TEST_MODE='timeout',PMX_TEST_OUTPUT=str(data)))
        try:
            record_player(folder,p,shadow/'Koikatu.exe');recover_player(folder)
            p.wait(timeout=10);self.assertFalse((folder/'owned-player.json').exists())
        finally:
            if p.poll() is None:p.kill();p.wait(timeout=10)

    def test_exited_suspended_record_cleared(self):
        folder,shadow,data=self.workspace()
        p=subprocess.Popen([str(shadow/'Koikatu.exe')],creationflags=0x4)
        try:
            record_player(folder,p,shadow/'Koikatu.exe');p.kill();p.wait(timeout=10)
            recover_player(folder);self.assertFalse((folder/'owned-player.json').exists())
        finally:
            if p.poll() is None:p.kill();p.wait(timeout=10)

    def test_pid_reuse_record_does_not_kill(self):
        folder,shadow,data=self.workspace()
        p=subprocess.Popen([str(shadow/'Koikatu.exe')],env=dict(os.environ,PMX_TEST_MODE='timeout',PMX_TEST_OUTPUT=str(data)))
        try:
            record_player(folder,p,shadow/'Koikatu.exe');path=folder/'owned-player.json';r=json.loads(path.read_text());r['created']-=1;path.write_text(json.dumps(r))
            recover_player(folder);self.assertIsNone(p.poll());self.assertFalse(path.exists())
        finally:p.kill();p.wait(timeout=10)

    def test_unrelated_process_not_closed(self):
        folder,shadow,data=self.workspace()
        unrelated=self.root/'unrelated-game';unrelated.mkdir()
        external=unrelated/'Koikatu.exe';external.write_bytes(self.exe.read_bytes())
        p=subprocess.Popen([str(external)],env=dict(os.environ,PMX_TEST_MODE='timeout',PMX_TEST_OUTPUT=str(data)))
        try:
            # Even a record with this PID/time cannot authorize a different path.
            record_player(folder,p,shadow/'Koikatu.exe');recover_player(folder);self.assertIsNone(p.poll())
            measure_player(shadow,folder,data,'Koikatu.exe','fixture','done.txt',dict(os.environ,PMX_TEST_MODE='success',PMX_TEST_OUTPUT=str(data)),lambda *a:None)
            self.assertIsNone(p.poll())
        finally:p.kill();p.wait(timeout=10)

    def test_setup_gate_releases_after_crash(self):
        ready=self.root/'gate-ready';name='Local\\PMX2KK.Test.'+str(os.getpid())
        code="import sys,time;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from process_guard import SetupGate;g=SetupGate(sys.argv[2]);g.acquire(print);Path(sys.argv[3]).write_text('ready');time.sleep(60)"
        p=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'setup'),name,str(ready)],creationflags=subprocess.CREATE_NO_WINDOW)
        gate=SetupGate(name)
        try:
            wait_file(ready);self.assertFalse(gate.try_acquire());p.kill();p.wait(timeout=10);self.assertTrue(gate.try_acquire())
        finally:
            if p.poll() is None:p.kill();p.wait(timeout=10)
            gate.close()


if __name__=='__main__':unittest.main(verbosity=2)
