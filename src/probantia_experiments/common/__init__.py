# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — common experiment harness
"""Run every experiment under the same three rules.

An experiment runs against one frozen frame and no other, its steps have no network unless the frame
declares it, and its random numbers come from a secret that was committed before the frame was
sealed. :mod:`probantia_experiments.common.harness` runs a step, and
:mod:`probantia_experiments.common.custody` keeps the secret until the frame is final.
"""
