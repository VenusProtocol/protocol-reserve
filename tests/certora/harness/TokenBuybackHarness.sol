// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { TokenBuyback } from "../../../contracts/ProtocolReserve/TokenBuyback.sol";

/// @dev Exposes the cap and slippage check on its own, for the math rules. Nothing is overridden.
contract TokenBuybackHarness is TokenBuyback {
    constructor(
        address destination_,
        address baseAsset_,
        address protocolShareReserve_,
        address resilientOracle_
    ) TokenBuyback(destination_, baseAsset_, protocolShareReserve_, resilientOracle_) {}

    function enforceCapAndDetectSlippage(
        address tokenIn,
        uint256 actualAmountIn,
        uint256 amountOut
    ) external {
        _enforceCapAndDetectSlippage(tokenIn, actualAmountIn, amountOut);
    }
}
