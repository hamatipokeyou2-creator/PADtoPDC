"""Regression test for schema 2, incremental updates, and refused removals."""
import copy
import importlib.util
import io
import json
import shutil
import tempfile
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("dictionary_updater",ROOT/"tools"/"update_dictionary.py")
u=importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)

def source_with(*tiles):
    im=Image.new("RGBA",(1024,1024))
    for i in tiles:
        x,y=i%10*102,i//10*102
        im.paste((40,90,200,255),(x,y,x+100,y+100))
    f=io.BytesIO()
    im.save(f,format="PNG")
    return f.getvalue()

def hashes(root):
    return {p.name:u.sha256(p.read_bytes()) for p in (root/"dictionary-pages").glob("*.png")}

original=u.read_meta(ROOT)
ids=u.verify(ROOT,original)
assert len(ids)==original["count"] and max(ids)==original["max_id"]
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    shutil.copytree(ROOT/"dictionary-pages",root/"dictionary-pages")
    shutil.copy(ROOT/"dictionary.json",root/"dictionary.json")
    old=hashes(root)
    pages={int(k):{"name":f"CARDS_{int(k):03}.PNG","sha":v} for k,v in original["pages"].items()}
    calls=[]
    def fetch(commit,entry):
        calls.append(entry["name"])
        return src
    result=u.update(root,"a"*40,pages,write=True,download=fetch)
    assert result["result"]=="unchanged" and not calls and hashes(root)==old
    # Append a source page with one new card. All original files stay byte-identical.
    new_page=max(pages)+1
    src=source_with(0)
    pages[new_page]={"name":f"CARDS_{new_page:03}.PNG","sha":u.git_blob_sha(src)}
    preview=u.update(root,"b"*40,pages,download=fetch)
    assert preview["added"]==[(new_page-1)*100+1] and preview["changed_pages"]==[new_page]
    assert hashes(root)==old and u.read_meta(root)==original
    result=u.update(root,"b"*40,pages,write=True,download=fetch)
    assert result["added"]==[(new_page-1)*100+1] and result["count"]==len(ids)+1
    assert calls==[pages[new_page]["name"]]*2
    assert all(hashes(root)[k]==v for k,v in old.items())
    current=u.read_meta(root)
    assert u.verify(root,current)==ids|{result["max_id"]}
    # Change an existing new card and append one more on the same source page.
    src=source_with(0,1)
    pages[new_page]["sha"]=u.git_blob_sha(src)
    result=u.update(root,"c"*40,pages,write=True,download=fetch)
    assert result["changed_pages"]==[new_page] and len(result["added"])==1
    assert all(hashes(root)[k]==v for k,v in old.items())
    current=u.read_meta(root)
    before=hashes(root)
    # Removing an occupied ID must stop without changing any local files.
    src=source_with(1)
    pages[new_page]["sha"]=u.git_blob_sha(src)
    try:
        u.update(root,"d"*40,pages,write=True,download=fetch)
        raise AssertionError("removal was accepted")
    except ValueError as e:
        assert "disappeared" in str(e)
    assert hashes(root)==before and u.read_meta(root)==current
print("OK: manifest + PNG integrity, unchanged source, preview, new page, changed page, removal blocked")
