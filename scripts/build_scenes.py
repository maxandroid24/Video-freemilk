"""Orchestrates the build on the runner: scenes -> concat -> audio mux."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import render  # noqa: E402


def has_ai_clip(scene):
    for ext in ("mp4", "mov", "webm"):
        p = f"assets/clips/scene{scene}.{ext}"
        if os.path.exists(p) and os.path.getsize(p) > 50_000:
            return p
    return None


def main():
    assemble_only = "--assemble-only" in sys.argv
    scenes_arg = os.environ.get("SCENES", "1,2,3")
    use_ai = os.environ.get("USE_AI", "true").lower() != "false"
    wanted = [int(x) for x in scenes_arg.replace(" ", "").split(",") if x]

    if not assemble_only:
        import multiprocessing as mp
        from captions import build_cues
        cues = build_cues()
        ai_jobs = []
        proc_jobs = []
        for sc in wanted:
            clip = has_ai_clip(sc) if use_ai else None
            if clip:
                print(f"scene{sc}: using AI clip {clip}", flush=True)
                ai_jobs.append((sc, clip))
            else:
                proc_jobs.append(sc)
        if len(proc_jobs) > 1:
            procs = [mp.Process(target=render.encode_scene, args=(sc,)) for sc in proc_jobs]
            for p in procs:
                p.start()
            for p in procs:
                p.join()
            bad = [p.exitcode for p in procs if p.exitcode != 0]
            if bad:
                raise SystemExit(f"scene render failed: {bad}")
        else:
            for sc in proc_jobs:
                render.encode_scene(sc)
        for sc, clip in ai_jobs:
            render.encode_scene_ai(sc, clip, cues)

    scenes = [f"build/scenes/scene{i}.mp4" for i in (1, 2, 3)]
    missing = [s for s in scenes if not os.path.exists(s)]
    if missing:
        print("missing scene renders:", missing)
        sys.exit(1)
    render.assemble(scenes)


if __name__ == "__main__":
    main()
