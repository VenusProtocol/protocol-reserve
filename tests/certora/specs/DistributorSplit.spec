import "../helpers/DistributorPsmSetup.spec";
import "../helpers/Rounding.spec";

/*
 * TreasuryTokenBuybackDistributor, `distribute`: how the balance of a token is split over the six buybacks.
 *
 * Every token is the standard one of TokenSummary.spec: no fee, no hook, any reason to revert. `distribute` has no
 * reentrancy lock. With such a token nothing can call back. And every transfer goes to one of six fixed addresses out
 * of the distributor's own balance, so a second call could only send the rest to the same buybacks.
 *
 * Assumption: no buyback is the distributor itself. The constructor does not check this. The six may be the same
 * address: the rules say what an address gets as the sum of the legs that name it.
 * Limits: lists of one token, or of two where the rule says so (`loop_iter` 2).
 */

methods {
    function MAX_BPS() external returns (uint256) envfree;
    function BTCB_WEIGHT() external returns (uint256) envfree;
    function ETH_WEIGHT() external returns (uint256) envfree;
    function XVS_WEIGHT() external returns (uint256) envfree;
    function USDT_WEIGHT() external returns (uint256) envfree;
    function USDC_WEIGHT() external returns (uint256) envfree;
    function U_WEIGHT() external returns (uint256) envfree;
}

function isBuyback(address account) returns bool {
    return account == BTCB_BUYBACK() || account == ETH_BUYBACK() || account == XVS_BUYBACK()
        || account == USDT_BUYBACK() || account == USDC_BUYBACK() || account == U_BUYBACK();
}

function buybacksAreOtherContracts() {
    // Assumption, see the header
    require !isBuyback(currentContract);
}

function buybacksAreNonzero() {
    requireInvariant addressesAreSet();
}

/// What `account` should get out of `balance`: 15% per leg for BTCB, ETH, USDT and USDC, 10% for XVS, each rounded
/// down, and for U all that is left
function shareOf(address account, mathint balance) returns mathint {
    mathint share15;
    mathint share10;
    // Names the two rounded quotients. Exactly one number fits each line
    require isFloor(share15, balance * 1500, 10000);
    require isFloor(share10, balance * 1000, 10000);
    mathint btcb = account == BTCB_BUYBACK() ? share15 : 0;
    mathint eth = account == ETH_BUYBACK() ? share15 : 0;
    mathint xvs = account == XVS_BUYBACK() ? share10 : 0;
    mathint usdt = account == USDT_BUYBACK() ? share15 : 0;
    mathint usdc = account == USDC_BUYBACK() ? share15 : 0;
    mathint u = account == U_BUYBACK() ? balance - 4 * share15 - share10 : 0;
    return btcb + eth + xvs + usdt + usdc + u;
}

// ---------------------------------------------------------------- one token

/// Every account gets exactly its legs of the balance, 0 when it is no buyback, and nothing stays behind
/// (`_distributeToken`)
rule splitIsExact(env e, address[] tokens, address account) {
    buybacksAreOtherContracts();
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][account];
    mathint accountBalance0 = tokenBalanceG[token][account];
    mathint share = shareOf(account, balance0);
    distribute(e, tokens);
    assert tokenSentG[token][currentContract][account] == sent0 + share;
    assert account != currentContract => tokenBalanceG[token][account] == accountBalance0 + share;
    assert tokenBalanceG[token][currentContract] == 0;
}

/// Two legs name the same buyback, and the balance does not divide evenly
rule splitIsExactSatisfy(env e, address[] tokens) {
    buybacksAreOtherContracts();
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][ETH_BUYBACK()];
    distribute(e, tokens);
    satisfy balance0 == 1019 && BTCB_BUYBACK() == ETH_BUYBACK() && ETH_BUYBACK() != XVS_BUYBACK()
        && ETH_BUYBACK() != USDT_BUYBACK() && ETH_BUYBACK() != USDC_BUYBACK() && ETH_BUYBACK() != U_BUYBACK()
        && tokenSentG[token][currentContract][ETH_BUYBACK()] == sent0 + 304;
}

/// The U buyback gets at least 30% of the balance, and less than 5 wei more than that: the dust of the five rounded
/// legs (the last transfer of `_distributeToken`)
rule remainderIsUnderFiveWeiAboveShare(env e, address[] tokens) {
    buybacksAreOtherContracts();
    require tokens.length == 1; // Scope: one token
    // Scope: the U buyback is in no other leg, so all it gets is the remainder
    require U_BUYBACK() != BTCB_BUYBACK() && U_BUYBACK() != ETH_BUYBACK() && U_BUYBACK() != XVS_BUYBACK()
        && U_BUYBACK() != USDT_BUYBACK() && U_BUYBACK() != USDC_BUYBACK();
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][U_BUYBACK()];
    distribute(e, tokens);
    mathint got = tokenSentG[token][currentContract][U_BUYBACK()] - sent0;
    assert got * 10000 >= balance0 * 3000;
    assert got * 10000 < balance0 * 3000 + 5 * 10000;
}

/// More than 4 wei above the exact share, so the bound of 5 is the smallest whole one
rule remainderIsUnderFiveWeiAboveShareSatisfy(env e, address[] tokens) {
    buybacksAreOtherContracts();
    require tokens.length == 1; // Scope: one token
    // Scope: the U buyback is in no other leg, so all it gets is the remainder
    require U_BUYBACK() != BTCB_BUYBACK() && U_BUYBACK() != ETH_BUYBACK() && U_BUYBACK() != XVS_BUYBACK()
        && U_BUYBACK() != USDT_BUYBACK() && U_BUYBACK() != USDC_BUYBACK();
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][U_BUYBACK()];
    distribute(e, tokens);
    mathint got = tokenSentG[token][currentContract][U_BUYBACK()] - sent0;
    satisfy got * 10000 > balance0 * 3000 + 4 * 10000;
}

/// Anyone can call `distribute`. It goes through exactly when the token is empty here, or works and its balance times
/// the largest weight fits in uint256
rule distributeRunsForAnyone(env e, address[] tokens) {
    buybacksAreNonzero();
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    distribute@withrevert(e, tokens);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0
        && (balance0 == 0 || (!tokenFailsG[token] && balance0 * 1500 <= max_uint256));
}

/// A token that refuses its transfer makes the call revert
rule distributeRunsForAnyoneSatisfy(env e, address[] tokens) {
    buybacksAreNonzero();
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    distribute@withrevert(e, tokens);
    bool ran = !lastReverted;
    satisfy !ran && e.msg.value == 0 && balance0 == 10000 && tokenFailsG[token];
}

/// A token the distributor does not hold is skipped without a single transfer, so not even a broken one stops the call
/// (the early return of `_distributeToken`)
rule emptyTokenIsSkipped(env e, address[] tokens, address anyToken, address from, address to) {
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    require tokenBalanceG[token][currentContract] == 0; // Scenario: nothing to distribute
    require e.msg.value == 0; // Scenario: no BNB sent, the function is not payable
    uint256 balance0 = tokenBalanceG[anyToken][from];
    mathint sent0 = tokenSentG[anyToken][from][to];
    distribute@withrevert(e, tokens);
    bool ran = !lastReverted;
    assert ran;
    assert tokenBalanceG[anyToken][from] == balance0 && tokenSentG[anyToken][from][to] == sent0;
}

/// With a token that refuses every transfer
rule emptyTokenIsSkippedSatisfy(env e, address[] tokens) {
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    require tokenBalanceG[token][currentContract] == 0; // Scenario: nothing to distribute
    distribute(e, tokens);
    satisfy tokenFailsG[token] && tokenBalanceG[token][BTCB_BUYBACK()] > 0;
}

/// The weights are 15, 15, 10, 15, 15 and 30% and add up to 100% (the public constants)
rule weightsAddUp() {
    assert BTCB_WEIGHT() == 1500 && ETH_WEIGHT() == 1500 && XVS_WEIGHT() == 1000;
    assert USDT_WEIGHT() == 1500 && USDC_WEIGHT() == 1500 && U_WEIGHT() == 3000;
    assert BTCB_WEIGHT() + ETH_WEIGHT() + XVS_WEIGHT() + USDT_WEIGHT() + USDC_WEIGHT() + U_WEIGHT() == MAX_BPS();
    assert MAX_BPS() == 10000;
}

/// A payout to the XVS buyback matches its public weight
rule weightsAddUpSatisfy(env e, address[] tokens) {
    buybacksAreOtherContracts();
    require tokens.length == 1; // Scope: one token
    address token = tokens[0];
    mathint balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][XVS_BUYBACK()];
    distribute(e, tokens);
    mathint got = tokenSentG[token][currentContract][XVS_BUYBACK()] - sent0;
    satisfy balance0 > 0 && got * MAX_BPS() == balance0 * XVS_WEIGHT();
}

// ---------------------------------------------------------------- two tokens

/// Both tokens of a list are split exactly, whatever their order, and also when they are the same token (`distribute`)
rule eachListedTokenIsSplit(env e, address[] tokens, uint256 i, address account) {
    buybacksAreOtherContracts();
    require tokens.length == 2; // Scope: two tokens
    require i < 2; // Scope: one of the two
    address token = tokens[i];
    mathint balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][account];
    mathint share = shareOf(account, balance0);
    distribute(e, tokens);
    assert tokenSentG[token][currentContract][account] == sent0 + share;
    assert tokenBalanceG[token][currentContract] == 0;
}

/// Two different tokens, both with a balance
rule eachListedTokenIsSplitSatisfy(env e, address[] tokens) {
    buybacksAreOtherContracts();
    require tokens.length == 2; // Scope: two tokens
    address first = tokens[0];
    address second = tokens[1];
    uint256 firstBalance0 = tokenBalanceG[first][currentContract];
    uint256 secondBalance0 = tokenBalanceG[second][currentContract];
    distribute(e, tokens);
    satisfy first != second && firstBalance0 > 10000 && secondBalance0 > 10000
        && tokenBalanceG[first][currentContract] == 0 && tokenBalanceG[second][currentContract] == 0;
}

/// A token listed twice makes no call fail that works with the token listed once, see `distributeRunsForAnyone`. That
/// it pays nothing twice is in `eachListedTokenIsSplit`
rule duplicateTokenIsHarmless(env e, address[] tokens) {
    buybacksAreOtherContracts();
    buybacksAreNonzero();
    require tokens.length == 2; // Scope: two tokens
    address token = tokens[0];
    require tokens[1] == token; // Scenario: the same token twice
    mathint balance0 = tokenBalanceG[token][currentContract];
    distribute@withrevert(e, tokens);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0
        && (balance0 == 0 || (!tokenFailsG[token] && balance0 * 1500 <= max_uint256));
}

rule duplicateTokenIsHarmlessSatisfy(env e, address[] tokens) {
    buybacksAreOtherContracts();
    buybacksAreNonzero();
    require tokens.length == 2; // Scope: two tokens
    address token = tokens[0];
    require tokens[1] == token; // Scenario: the same token twice
    uint256 balance0 = tokenBalanceG[token][currentContract];
    distribute@withrevert(e, tokens);
    bool ran = !lastReverted;
    satisfy ran && balance0 > 10000 && tokenBalanceG[token][currentContract] == 0;
}

/// A token that is not in the list does not move. Of a listed one only the distributor and the buybacks see their
/// balance change. No allowance changes (`distribute`)
rule distributeTouchesNothingElse(env e, address[] tokens, address anyToken, address account, address spender) {
    require tokens.length == 2; // Scope: two tokens
    bool listed = tokens[0] == anyToken || tokens[1] == anyToken;
    bool party = account == currentContract || isBuyback(account);
    uint256 balance0 = tokenBalanceG[anyToken][account];
    uint256 allowance0 = tokenAllowanceG[anyToken][account][spender];
    distribute(e, tokens);
    assert !listed || !party => tokenBalanceG[anyToken][account] == balance0;
    assert tokenAllowanceG[anyToken][account][spender] == allowance0;
}

/// An unlisted token stays on the distributor while a listed one leaves
rule distributeTouchesNothingElseSatisfy(env e, address[] tokens, address anyToken) {
    require tokens.length == 2; // Scope: two tokens
    address token = tokens[0];
    bool listed = token == anyToken || tokens[1] == anyToken;
    uint256 balance0 = tokenBalanceG[token][currentContract];
    uint256 otherBalance0 = tokenBalanceG[anyToken][currentContract];
    distribute(e, tokens);
    satisfy !listed && balance0 > 10000 && otherBalance0 > 0 && tokenBalanceG[token][currentContract] == 0
        && tokenBalanceG[anyToken][currentContract] == otherBalance0;
}

// ---------------------------------------------------------------- fixed addresses

use invariant addressesAreSet;

/// All six buybacks differ
rule addressesAreSetSatisfy() {
    requireInvariant addressesAreSet();
    address btcb = BTCB_BUYBACK();
    address eth = ETH_BUYBACK();
    address xvs = XVS_BUYBACK();
    satisfy btcb != eth && eth != xvs && xvs != btcb && USDT_BUYBACK() != USDC_BUYBACK() && U_BUYBACK() != btcb
        && VAI() != STABLE_TOKEN() && TREASURY() != VAI_PSM();
}
