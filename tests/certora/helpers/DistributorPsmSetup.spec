import "PsmSummary.spec";

/*
 * What the specs about the VAI conversion of TreasuryTokenBuybackDistributor share: the assumptions about the fixed
 * addresses, and names for the values they read. The constructor checks that each address is nonzero and nothing else.
 *
 * The rules call the conversion with `@withrevert`. Without it the prover also drops the runs in which a model reverts
 * and the contract catches it, so a refused swap would not be checked at all.
 */

methods {
    function VAI_PSM() external returns (address) envfree;
    function TREASURY() external returns (address) envfree;
    function BTCB_BUYBACK() external returns (address) envfree;
    function ETH_BUYBACK() external returns (address) envfree;
    function XVS_BUYBACK() external returns (address) envfree;
    function USDT_BUYBACK() external returns (address) envfree;
    function USDC_BUYBACK() external returns (address) envfree;
    function U_BUYBACK() external returns (address) envfree;
}

/// The constructor rejects address 0 for every fixed address (TreasuryTokenBuybackDistributor.sol:144 to :153). Checked
/// in DistributorSplit.conf
invariant addressesAreSet()
    BTCB_BUYBACK() != 0 && ETH_BUYBACK() != 0 && XVS_BUYBACK() != 0 && USDT_BUYBACK() != 0 && USDC_BUYBACK() != 0
        && U_BUYBACK() != 0 && VAI() != 0 && VAI_PSM() != 0 && STABLE_TOKEN() != 0 && TREASURY() != 0;

function conversionSetup() {
    // `try this...` checks that the distributor has code, and it has: it is deployed
    require nativeCodesize[currentContract] != 0;
    // Assumption: the PSM is a contract of its own. The distributor has no `swapVAIForStable`, so as its own PSM it
    // would revert, which the PSM model does not know
    require VAI_PSM() != currentContract;
    // Assumption: VAI and the stable token are two tokens, and neither the treasury is the PSM nor the PSM pays its fee
    // to the distributor
    require VAI() != STABLE_TOKEN();
    require TREASURY() != VAI_PSM();
    require psmTreasuryG[VAI_PSM()] != currentContract;
    // Worst case: nobody has refreshed the price yet, so the distributor reads the old one and the PSM the new one
    require !priceRefreshedG[psmOracleG[VAI_PSM()]][STABLE_TOKEN()];
}

/// The PSM, its oracle and both tokens work. Whether the PSM holds enough of the stable token is left to the rule
function everythingWorks() {
    // Scenario: none of the outside reasons to revert
    require !psmMissingG[VAI_PSM()] && !psmFailsG[VAI_PSM()];
    require !tokenFailsG[VAI()] && !tokenFailsG[STABLE_TOKEN()];
    require !priceFailsG[psmOracleG[VAI_PSM()]][STABLE_TOKEN()];
    // Scenario: prices are nonzero (ResilientOracle reverts instead of returning 0)
    require stalePrice() != 0 && freshPrice() != 0;
    requireInvariant addressesAreSet();
    // The constructor and the setter of the PSM reject a zero treasury
    require psmTreasuryG[VAI_PSM()] != 0;
}

/// The price before the PSM refreshes it
function stalePrice() returns uint256 {
    return oldPriceG[psmOracleG[VAI_PSM()]][STABLE_TOKEN()];
}

/// The price after the PSM refreshes it
function freshPrice() returns uint256 {
    return newPriceG[psmOracleG[VAI_PSM()]][STABLE_TOKEN()];
}

function heldVai() returns uint256 {
    return tokenBalanceG[VAI()][currentContract];
}

function vaiAllowance() returns uint256 {
    return tokenAllowanceG[VAI()][currentContract][VAI_PSM()];
}

/// Stable tokens the PSM has sent the treasury so far
function paidToTreasury() returns mathint {
    return tokenSentG[STABLE_TOKEN()][VAI_PSM()][TREASURY()];
}

/// VAI the distributor has paid the PSM as a fee so far
function feePaid() returns mathint {
    return tokenSentG[VAI()][currentContract][psmTreasuryG[VAI_PSM()]];
}
