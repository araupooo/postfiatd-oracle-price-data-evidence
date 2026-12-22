#!/usr/bin/env bash
# Fetch postfiatd at the pinned commit, verify HEAD, and grep anchor
# symbols as spot checks. The greps below are anchors only: they do
# not verify every line cited in REPORT.md.
set -euo pipefail
PIN=0085a1ff885d6a446369cf73a4430f75af22be55
WORK="$(mktemp -d)"
echo "+ git init $WORK && cd $WORK"
git init -q "$WORK" && cd "$WORK"
echo "+ git remote add origin https://github.com/postfiatorg/postfiatd.git"
git remote add origin https://github.com/postfiatorg/postfiatd.git
echo "+ git fetch --depth 1 origin $PIN"
git fetch -q --depth 1 origin "$PIN"
echo "+ git checkout FETCH_HEAD"
git checkout -q FETCH_HEAD
echo "+ git rev-parse HEAD"
HEAD_SHA="$(git rev-parse HEAD)"
echo "$HEAD_SHA"
test "$HEAD_SHA" = "$PIN"
echo "PIN VERIFIED: HEAD == $PIN"
echo "+ grep -n maxOracleDataSeries include/xrpl/protocol/Protocol.h"
grep -n "maxOracleDataSeries" include/xrpl/protocol/Protocol.h
echo "+ grep -n maxLastUpdateTimeDelta include/xrpl/protocol/Protocol.h"
grep -n "maxLastUpdateTimeDelta" include/xrpl/protocol/Protocol.h
echo "+ grep -n maxPriceScale include/xrpl/protocol/Protocol.h"
grep -n "maxPriceScale" include/xrpl/protocol/Protocol.h
echo "+ grep -n featurePriceOracle include/xrpl/protocol/detail/transactions.macro"
grep -n "featurePriceOracle" include/xrpl/protocol/detail/transactions.macro
echo "+ grep -n ttORACLE_SET include/xrpl/protocol/detail/transactions.macro"
grep -n "ttORACLE_SET" include/xrpl/protocol/detail/transactions.macro
echo "+ grep -n ttORACLE_DELETE include/xrpl/protocol/detail/transactions.macro"
grep -n "ttORACLE_DELETE" include/xrpl/protocol/detail/transactions.macro
echo "+ grep -n ltORACLE include/xrpl/protocol/detail/ledger_entries.macro"
grep -n "ltORACLE" include/xrpl/protocol/detail/ledger_entries.macro
echo "+ grep -n SetOracle::preflight src/xrpld/app/tx/detail/SetOracle.cpp"
grep -n "SetOracle::preflight" src/xrpld/app/tx/detail/SetOracle.cpp
echo "+ grep -n SetOracle::preclaim src/xrpld/app/tx/detail/SetOracle.cpp"
grep -n "SetOracle::preclaim" src/xrpld/app/tx/detail/SetOracle.cpp
echo "+ grep -n SetOracle::doApply src/xrpld/app/tx/detail/SetOracle.cpp"
grep -n "SetOracle::doApply" src/xrpld/app/tx/detail/SetOracle.cpp
echo "+ grep -n DeleteOracle::preclaim src/xrpld/app/tx/detail/DeleteOracle.cpp"
grep -n "DeleteOracle::preclaim" src/xrpld/app/tx/detail/DeleteOracle.cpp
echo "+ grep -n DeleteOracle::deleteOracle src/xrpld/app/tx/detail/DeleteOracle.cpp"
grep -n "DeleteOracle::deleteOracle" src/xrpld/app/tx/detail/DeleteOracle.cpp
echo "+ grep -n tecINVALID_UPDATE_TIME include/xrpl/protocol/TER.h"
grep -n "tecINVALID_UPDATE_TIME" include/xrpl/protocol/TER.h
echo "+ grep -n tecTOKEN_PAIR_NOT_FOUND include/xrpl/protocol/TER.h"
grep -n "tecTOKEN_PAIR_NOT_FOUND" include/xrpl/protocol/TER.h
echo "+ grep -n doGetAggregatePrice src/xrpld/rpc/handlers/GetAggregatePrice.cpp"
grep -n "doGetAggregatePrice" src/xrpld/rpc/handlers/GetAggregatePrice.cpp
echo "+ grep -n fixPriceOracleOrder src/xrpld/app/tx/detail/SetOracle.cpp"
grep -n "fixPriceOracleOrder" src/xrpld/app/tx/detail/SetOracle.cpp
echo "+ grep -n epoch_offset include/xrpl/basics/chrono.h"
grep -n "epoch_offset" include/xrpl/basics/chrono.h
echo "+ grep -n sfPriceData src/libxrpl/protocol/InnerObjectFormats.cpp"
grep -n "sfPriceData" src/libxrpl/protocol/InnerObjectFormats.cpp
echo "UPSTREAM PIN CHECK PASS"
