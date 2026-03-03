"""Performance tests for Making-Shorts pipeline.

These tests validate SLA (Service Level Agreement) targets for the
remix_pipeline() cache-based Shorts generation workflow.

Run with:
    pytest tests/performance/ -v -m performance

SLA Targets (architect-agent v2, 2026-02-28):
    Cache HIT  total: < 19 seconds
    Cold Start total: < 58 seconds

Stage breakdown:
    | Stage        | Cache HIT | Cold Start |
    |--------------|-----------|------------|
    | Cache Probe  |  < 0.5 s  |  < 0.5 s   |
    | Search       |   0 s     |  < 5 s     |
    | Download     |   0 s     |  < 20 s    |
    | Whisper      |   0 s     |  < 15 s    |
    | Script gen   |  < 8 s    |  < 8 s     |
    | FFmpeg edit  |  < 10 s   |  < 15 s    |
    | TOTAL        |  < 19 s   |  < 58 s    |

New modules under test:
    - shorts_maker.workflows.cache_probe.CacheProbe
    - shorts_maker.video_editor.fast_editor.FastEditor
    - shorts_maker.workflows.remix_pipeline.remix_pipeline
"""
