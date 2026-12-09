"""Explicit local companion launcher; close terminal or Ctrl+C to stop."""
import webbrowser
import api,brain
if __name__=="__main__":
 s=api.make_server(port=brain.PROFILE["port"])
 url=f"http://127.0.0.1:{s.server_port}/app"
 print("Local only:",url,flush=True)
 print("Owner token file (open privately):",api.keyfile(),flush=True)
 print("Close this terminal or press Ctrl+C to stop.",flush=True)
 webbrowser.open(url)
 try:s.serve_forever()
 except KeyboardInterrupt:pass
 finally:s.server_close()
