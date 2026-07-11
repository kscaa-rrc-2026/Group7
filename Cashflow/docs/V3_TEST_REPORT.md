# V3 Test Report

## Scope

This report covers the V3 source tree and the packaged Windows executable rebuilt from it. V1 and V2 are separate artifacts and are not modified by the V3 build.

## Test evidence

The final release process recorded the following results on 2026-07-11:

| Check | Expected result | Result |
| --- | --- | --- |
| Unit and integration tests | No failures | Passed: `54 passed, 368 warnings in 3.72s` |
| Streamlit AppTest | Zero unhandled exceptions | Passed in source runtime |
| Regular sample workbooks | 60 rows per dataset and valid | Passed in prior sample validation |
| Edge-case workbooks | Validation issues are reported without traceback | Passed in prior sample validation |
| V3 executable startup | Browser responds on localhost:8503 | Passed: bundled exe returned HTTP 200 from `dist_build_v3_20260711_014439` |
| Excel demonstration | Opens with formulas and instructions | Passed in prior release validation |
| Architecture diagram | Present in release folder | Included in final release assembly |

## Required regression areas

The automated suite covers import validation, deterministic forecast roll-forward, statistical forecasting, V2 action behavior, V3 manufacturing, working capital, treasury, covenants, governance persistence, aging, concentration, sensitivity, reverse stress, and plan approval/freeze. The operator should additionally run the packaged executable with both regular and edge-case samples after every rebuild.
