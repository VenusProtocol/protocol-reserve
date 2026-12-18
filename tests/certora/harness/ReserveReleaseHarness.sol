// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { ProtocolShareReserveHarness } from "./ProtocolShareReserveHarness.sol";

/// @dev Exposes the release of one asset on its own, so the exact rules can cover more targets. Nothing is overridden.
contract ReserveReleaseHarness is ProtocolShareReserveHarness {
    constructor(
        address corePoolComptroller_,
        address wbnb_,
        address vbnb_
    ) ProtocolShareReserveHarness(corePoolComptroller_, wbnb_, vbnb_) {}

    /// @dev What `releaseFunds` does for each entry of its list, under the same lock
    function releaseOne(address comptroller, address asset) external nonReentrant {
        _releaseFund(comptroller, asset);
    }
}
