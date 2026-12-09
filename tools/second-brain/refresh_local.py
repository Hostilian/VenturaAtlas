"""Refresh existing local sources; no git pull, no network, no source writes."""
import brain,knowledge,search_index,json
if __name__=="__main__":
 c=brain.connect()
 try:
  snapshot=brain.snapshot(c)
  docs=knowledge.index_documents(c)
  ranked=search_index.ensure(c)
  print(json.dumps({"profile":brain.PROFILE["id"],"snapshot_records":snapshot["records"],"documents":docs["documents"],"collections":docs["collections"],"links":docs["links"],"skipped":docs["skipped"],"ranked_search":ranked,"counts":brain.count(c)}))
 finally:c.close()
