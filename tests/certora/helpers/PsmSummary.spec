import "TokenSummary.spec";
import "OracleSummary.spec";

/*
 * The VAI Peg Stability Module, as TreasuryTokenBuybackDistributor uses it.
 *
 * `swapVAIForStable` follows the real code step by step (PegStability.sol in venus-protocol 9.7.0): it refreshes the
 * price, values the stable amount at the higher of one dollar and the price, adds the fee, pulls the fee, burns the rest
 * of the VAI and pays the stable token out of its own balance. It reverts where the real code does. `psmFailsG` covers
 * the reasons the model has no state for: paused, too little VAI minted through it, or its own lock.
 * The PSM is taken to trade the distributor's VAI and stable token. The distributor does not check this.
 */

methods {
    function VAI() external returns (address) envfree;
    function STABLE_TOKEN() external returns (address) envfree;

    function _.feeOut() external => psmRead(calledContract, psmFeeOutG[calledContract]) expect uint256;
    function _.ONE_DOLLAR() external => psmRead(calledContract, psmOneDollarG[calledContract]) expect uint256;
    function _.oracle() external => psmOracle(calledContract) expect address;
    function _.swapVAIForStable(address receiver, uint256 stableOut) external with (env e)
        => psmSwap(calledContract, e.msg.sender, receiver, stableOut) expect uint256;
}

persistent ghost mapping(address => bool) psmFailsG;
/// The address has no code
persistent ghost mapping(address => bool) psmMissingG;
/// Every setter rejects a fee of 100% or more (PegStability.sol, `InvalidFee`)
persistent ghost mapping(address => uint256) psmFeeOutG {
    axiom forall address psm. psmFeeOutG[psm] < 10000;
}
/// `10 ** (36 - decimals)` with at most 18 decimals, so never 0
persistent ghost mapping(address => uint256) psmOneDollarG {
    axiom forall address psm. psmOneDollarG[psm] >= 10^18 && psmOneDollarG[psm] <= 10^36;
}
persistent ghost mapping(address => address) psmOracleG;
persistent ghost mapping(address => address) psmTreasuryG;
/// VAI burned per account
ghost mapping(address => mathint) vaiBurnedG;

function psmRead(address psm, uint256 value) returns uint256 {
    if (psmMissingG[psm]) {
        revert();
    }
    return value;
}

function psmOracle(address psm) returns address {
    if (psmMissingG[psm]) {
        revert();
    }
    return psmOracleG[psm];
}

/// The price the PSM sells the stable token at
function psmPriceOut(address psm, uint256 price) returns uint256 {
    return price > psmOneDollarG[psm] ? price : psmOneDollarG[psm];
}

function psmSwap(address psm, address caller, address receiver, uint256 stableOut) returns uint256 {
    if (psmMissingG[psm] || psmFailsG[psm] || receiver == 0 || stableOut == 0) {
        revert();
    }
    refreshPrice(psmOracleG[psm], STABLE_TOKEN());
    uint256 priceOut = psmPriceOut(psm, priceOf(psmOracleG[psm], STABLE_TOKEN()));
    if (stableOut * priceOut > max_uint256) {
        revert();
    }
    uint256 burned = assert_uint256(stableOut * priceOut / 10^18);
    if (burned * psmFeeOutG[psm] > max_uint256) {
        revert();
    }
    // A fee that rounds down to 0 reverts (PegStability.sol, `AmountTooSmall`)
    if (psmFeeOutG[psm] != 0 && burned * psmFeeOutG[psm] < 10000) {
        revert();
    }
    uint256 fee = assert_uint256(burned * psmFeeOutG[psm] / 10000);
    if (burned + fee > tokenBalanceG[VAI()][caller]) {
        revert();
    }
    if (fee != 0) {
        tokenTransferFrom(VAI(), psm, caller, psmTreasuryG[psm], fee);
    }
    tokenSpendAllowance(VAI(), caller, psm, burned);
    tokenBalanceG[VAI()][caller] = require_uint256(tokenBalanceG[VAI()][caller] - burned);
    vaiBurnedG[caller] = vaiBurnedG[caller] + burned;
    tokenTransfer(STABLE_TOKEN(), psm, receiver, stableOut);
    return burned;
}
