// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { RiskFundV2 } from "../../../contracts/ProtocolReserve/RiskFundV2.sol";

/// @dev Reads the initializer version, which no function of RiskFundV2 does. The prover can only follow a storage
///      variable that the code uses. Nothing is overridden.
contract RiskFundV2Harness is RiskFundV2 {
    function initializedVersion() external view returns (uint8) {
        return _getInitializedVersion();
    }
}
