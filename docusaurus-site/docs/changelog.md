---
sidebar_label: Changelogs
title: Changelog
description: Whats new in the SDK
---

## Unreleased

- Full-horizon valuations and time-varying losses from uploaded Excel loss files. [Example Here](Examples/Valuations/full-horizon-loss-files)
  - New `download_loss_template` for the blank Amun Loss Template.
  - New `upload_loss_file`, `get_loss_files` and `delete_loss_file`.
  - New `get_valuation_files` and `download_valuation_files` for the additional full-horizon files.
  - `create_valuation` documents the `fullHorizonMode`, `lossSource` and `lossFileId` fields.
  - `get_valuation_results` takes an optional `save_to` path, needed for the `excel` format.
- Fix `update_valuation`, which built an invalid URL.

## Version 1.0.6 ![Latest](https://img.shields.io/badge/-Latest-ffcc00?style=for-the-badge)

_Date: 31-07-2025_

- Remove unused `obstacleHeight` parameter from load factor and valuation input validation.
- Minor documentation improvements.

## Version 1.0.5 (https://img.shields.io/badge/-Latest-ffcc00?style=for-the-badge)

_Date: 11-04-2024_

- Remove unused `roughnessLength` parameter from Load Factor API

## Version 1.0.4

_Date: 2-04-2024_

- `LoadFactorBaseParameters` class no longer provides `useReanalysisCorrection` field which in reality only applies to the `BuiltInWindParameters`

## Version 1.0.3

_Date: 5-02-2024_

- Support for uploaded generation for load factor simulations. [Example Here](Examples/Load%20Factors/common#calculate-load-factors-from-collected-production-data)