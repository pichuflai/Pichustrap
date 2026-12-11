import argparse,json
from .core import PROFILES,audit,apply_profile,apply_custom,list_backups,restore_backup,compare_with_profile
from .services.sober_manager import detect
from .services.texture_lab import potato_texture
from .services.profile_manager import export_profile,import_profile
from .services.resource_advisor import recommend_profile, gpu_diagnostics

def main():
    p=argparse.ArgumentParser(description="Pichustrap Roblox Optimizer")
    s=p.add_subparsers(dest="cmd",required=True)
    s.add_parser("profiles"); s.add_parser("audit"); s.add_parser("backups"); s.add_parser("sober"); s.add_parser("recommend"); s.add_parser("gpu-diagnostics")
    a=s.add_parser("apply"); a.add_argument("--profile",choices=[name for name in PROFILES if name != "custom"],required=True); a.add_argument("--dry-run",action="store_true")
    r=s.add_parser("restore"); r.add_argument("--file",required=True)
    c=s.add_parser("compare"); c.add_argument("--profile",choices=list(PROFILES),required=True)
    t=s.add_parser("texture"); t.add_argument("image"); t.add_argument("--width",type=int,default=24); t.add_argument("--height",type=int,default=24); t.add_argument("--colors",type=int,default=4); t.add_argument("--grayscale",action="store_true")
    e=s.add_parser("export-profile"); e.add_argument("--profile",choices=PROFILES,required=True); e.add_argument("--output",required=True)
    i=s.add_parser("validate-profile"); i.add_argument("file")
    x=p.parse_args()
    if x.cmd=="profiles":
        for k,v in PROFILES.items(): print(f"{k:12} {v['label']}")
    elif x.cmd=="audit": print(json.dumps(audit(),indent=2,ensure_ascii=False))
    elif x.cmd=="backups":
        for f in list_backups(): print(f)
    elif x.cmd=="sober": print(json.dumps(detect(),indent=2,ensure_ascii=False))
    elif x.cmd=="recommend": print(json.dumps(recommend_profile(),indent=2,ensure_ascii=False))
    elif x.cmd=="gpu-diagnostics": print(json.dumps(gpu_diagnostics(),indent=2,ensure_ascii=False))
    elif x.cmd=="apply": print(json.dumps(apply_profile(x.profile,dry_run=x.dry_run),indent=2,ensure_ascii=False))
    elif x.cmd=="restore": print("Restored:",restore_backup(x.file))
    elif x.cmd=="compare":
        rows=compare_with_profile(x.profile); print("\n".join(f"{k}: current={old} | profile={new}" for k,old,new in rows) or "No differences.")
    elif x.cmd=="texture": print(potato_texture(x.image,size=(x.width,x.height),colors=x.colors,grayscale=x.grayscale))
    elif x.cmd=="export-profile": print(export_profile(x.profile,x.output))
    elif x.cmd=="validate-profile": print(json.dumps(import_profile(x.file),indent=2,ensure_ascii=False))
if __name__=="__main__": main()
