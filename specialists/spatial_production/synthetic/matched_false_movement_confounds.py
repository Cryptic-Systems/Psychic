"""Matched false-movement confound audit for frequency-resolved Spatial proxies."""
from __future__ import annotations
import argparse, itertools, json, math, statistics, tempfile
from collections import defaultdict
from pathlib import Path
try:
    from .frequency_resolved_spatial_ild import BAND_NAMES, measure_frequency_resolved_ild
    from .generator import SceneConfig, render_scene
except ImportError:
    from frequency_resolved_spatial_ild import BAND_NAMES, measure_frequency_resolved_ild
    from generator import SceneConfig, render_scene

RECIPES = (("harmonic", "noise"), ("harmonic", "percussive"), ("harmonic", "harmonic"))
OFFSETS = (0.0, 180.0, 600.0)
LEVELS = (0.0, -12.0)
CONDITIONS = ("static", "true_movement", "level_modulation", "frequency_dependent_pan", "reverb_only", "combined_confounds")
METRICS = ("std_ild_db", "p90_p10_ild_range_db")

def percentile(values, q):
    values = sorted(values)
    if not values: return 0.0
    pos = (len(values)-1)*q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo]*(1-(pos-lo)) + values[hi]*(pos-lo)

def summary(values):
    return {"count":len(values), "median":statistics.median(values) if values else None,
            "p10":percentile(values,.1), "p90":percentile(values,.9),
            "positive_fraction":sum(v>0 for v in values)/len(values) if values else None}

def make_config(seed, recipe, offset, level, condition):
    movement = (0.0, 0.18) if condition == "true_movement" else (0.0, 0.0)
    modulation = (0.0, 0.72) if condition in ("level_modulation","combined_confounds") else ()
    rates = (0.0, 1.7) if modulation else ()
    phases = (0.0, 0.4) if modulation else ()
    freq_pan = condition in ("frequency_dependent_pan","combined_confounds")
    reverb = condition in ("reverb_only","combined_confounds")
    return SceneConfig(
        seed=seed, source_seed=seed+500000, sample_rate=12000, duration_s=2.0,
        source_count=2, source_level_db=-6.0, source_level_offsets_db=(0.0,level),
        source_kinds=recipe, source_pan_offsets=(-0.35,0.35),
        source_movement_extents=movement, movement_cycles=1.0,
        source_frequency_offsets_hz=(0.0,offset),
        source_pan_low_offsets=(0.0,-0.45) if freq_pan else (),
        source_pan_high_offsets=(0.0,0.45) if freq_pan else (),
        frequency_pan_crossover_hz=700.0,
        source_envelope_modulation_depths=modulation,
        source_envelope_modulation_rates_hz=rates,
        source_envelope_modulation_phases_rad=phases,
        reverb_decay_s=0.45 if reverb else 0.0, direct_to_reverb_db=6.0,
        stereo_width=0.0)

def run_audit(output_dir, pairs_per_cell=4, seed_offset=0):
    if not isinstance(pairs_per_cell,int) or not 2 <= pairs_per_cell <= 20:
        raise ValueError("pairs_per_cell must be in [2,20]")
    Path(output_dir).mkdir(parents=True,exist_ok=True)
    factors=list(itertools.product(RECIPES,OFFSETS,LEVELS))
    paired=defaultdict(list); valid=defaultdict(list)
    with tempfile.TemporaryDirectory(prefix="psychic-false-movement-") as tmp:
        work=Path(tmp)
        for cell,(recipe,offset,level) in enumerate(factors):
            for pair in range(pairs_per_cell):
                seed=1190000+seed_offset+cell*1009+pair*41
                measures={}
                for condition in CONDITIONS:
                    wav=work/f"{cell:03d}-{pair:02d}-{condition}.wav"
                    render_scene(make_config(seed,recipe,offset,level,condition),wav)
                    measures[condition]=measure_frequency_resolved_ild(wav)
                for band in BAND_NAMES:
                    base=measures["static"]["band_summaries"][band]
                    for condition in CONDITIONS:
                        data=measures[condition]["band_summaries"][band]
                        valid[(condition,band)].append(data["valid_frame_fraction"])
                        for metric in METRICS:
                            if data[metric] is not None and base[metric] is not None:
                                paired[(condition,band,metric)].append(data[metric]-base[metric])
    result={condition:{band:{metric:summary(paired[(condition,band,metric)]) for metric in METRICS}
                       for band in BAND_NAMES} for condition in CONDITIONS}
    return {
        "schema_version":1,"experiment":"matched_false_movement_confounds",
        "seed_offset":seed_offset,"factorial_cells":len(factors),
        "pairs_per_cell":pairs_per_cell,"paired_scene_count":len(factors)*pairs_per_cell,
        "rendered_scene_count":len(factors)*pairs_per_cell*len(CONDITIONS),
        "factors":{"source_recipes":[list(x) for x in RECIPES],
                   "source_1_frequency_offset_hz":list(OFFSETS),
                   "source_1_level_db_relative_to_source_0":list(LEVELS),
                   "conditions":list(CONDITIONS),"true_movement_extent":0.18,
                   "envelope_modulation_depth":0.72,"envelope_modulation_rate_hz":1.7,
                   "frequency_pan_offsets":[-0.45,0.45],"reverb_decay_s":0.45},
        "paired_delta_vs_static":result,
        "valid_frame_fraction_median":{c:{b:statistics.median(valid[(c,b)]) if valid[(c,b)] else None for b in BAND_NAMES} for c in CONDITIONS},
        "audio_retention":"temporary WAVs deleted; aggregate summaries only",
        "estimator_fitted":False,"thresholds_calibrated":False,"human_gold_present":False,
        "interpretation_limit":"synthetic aggregate bandwise ILD confound audit; not perceptual source tracking or proof a cue is heard as motion"}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir",required=True); p.add_argument("--report",required=True)
    p.add_argument("--pairs-per-cell",type=int,default=4); p.add_argument("--seed-offset",type=int,default=0)
    a=p.parse_args(argv); report=run_audit(a.output_dir,a.pairs_per_cell,a.seed_offset)
    out=Path(a.report); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,sort_keys=True)); return 0
if __name__=="__main__": raise SystemExit(main())
