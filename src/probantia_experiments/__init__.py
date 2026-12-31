# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — package identity
"""Probantia Experiments: score a forecast experiment by a rule that was frozen before it ran.

The package is a prototype with five capabilities: the harness that every experiment runs in, in
:mod:`probantia_experiments.common`; the score of a paired improvement over three alternatives, in
:mod:`probantia_experiments.improvement`; the study that holds the results behind a score against a
frozen plan, in :mod:`probantia_experiments.study`; the planted challenge that finds out whether a
check notices hidden defects, in :mod:`probantia_experiments.challenge`; and the study that asks
whether a model knows where it holds, in :mod:`probantia_experiments.boundary`.
:mod:`probantia_experiments.describe` prints the declared state of the repository. The package holds
no experiment and makes no claim.
"""

__all__ = ["__version__"]

__version__ = "0.0.2"
