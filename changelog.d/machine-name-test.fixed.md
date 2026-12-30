<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — changelog entry
-->

A test asks the kernel for the name that a 32-bit program sees, so that the harness meets a machine it does not know. An
ARM processor that runs no 32-bit programs refuses that, and the test failed there although the harness was right. The
test reads the answer now, and it meets such a kernel on every machine.
