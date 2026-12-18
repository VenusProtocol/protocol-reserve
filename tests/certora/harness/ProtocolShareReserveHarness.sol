// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { ProtocolShareReserve } from "../../../contracts/ProtocolReserve/ProtocolShareReserve.sol";

/// @dev Adds views over the two lists, so a rule can state a property of the whole list. Nothing is overridden.
contract ProtocolShareReserveHarness is ProtocolShareReserve {
    constructor(
        address corePoolComptroller_,
        address wbnb_,
        address vbnb_
    ) ProtocolShareReserve(corePoolComptroller_, wbnb_, vbnb_) {}

    /// @dev Sum of the percentages of one schema, added up in uint256
    function percentageSum(Schema schema) external view returns (uint256 sum) {
        for (uint256 i; i < distributionTargets.length; ++i) {
            if (distributionTargets[i].schema == schema) sum += distributionTargets[i].percentage;
        }
    }

    /// @dev How often a schema and destination pair is in the list of targets
    function targetCount(Schema schema, address destination) external view returns (uint256 count) {
        for (uint256 i; i < distributionTargets.length; ++i) {
            if (distributionTargets[i].schema == schema && distributionTargets[i].destination == destination) ++count;
        }
    }

    /// @dev How often an address is in the list of additional registries
    function registryCount(address registry) external view returns (uint256 count) {
        for (uint256 i; i < additionalPoolRegistries.length; ++i) {
            if (additionalPoolRegistries[i] == registry) ++count;
        }
    }
}
