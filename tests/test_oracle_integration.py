# tests/test_oracle_integration.py
# Unit + local-chain integration tests verifying XAU/USD & XAG/USD oracle price reading
# and dynamic Community Trust reserve USD valuation.

import asyncio
import json
import os
import time
import unittest
import urllib.request
from web3 import Web3

from constants import (
    ORACLE_CONFIG,
    PYTH_XAU_USD_PRICE_ID,
    PYTH_XAG_USD_PRICE_ID,
    PREPACKAGED_ABIS
)
from web3_helper import (
    Web3Helper,
    normalize_oracle_symbol,
    scale_price_to_usd18,
    scale_pyth_price_to_usd18,
    compute_reserve_valuation_usd
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLD_ANSWER_8 = 359694000000       # $3,596.94 / troy oz
SILVER_ANSWER_8 = 4100000000       # $41.00 / troy oz
GOLD_PRICE = 3596.94
SILVER_PRICE = 41.00
GOLD_OUNCES = 100.0
SILVER_OUNCES = 25.5


def _local_rpc_up():
    rpc = os.getenv("ROBINHOOD_CHAIN_RPC_URL", "http://127.0.0.1:8545")
    try:
        payload = {"jsonrpc": "2.0", "method": "eth_chainId", "params": [], "id": 1}
        req = urllib.request.Request(
            rpc, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=2) as resp:
            return json.load(resp).get("result") is not None
    except Exception:
        return False


def _artifact(name):
    path = os.path.join(ROOT_DIR, f"{name}.json")
    if not os.path.exists(path):
        return None
    with open(path, "r") as f:
        return json.load(f)


class TestOracleMath(unittest.TestCase):
    def test_symbol_aliases(self):
        for alias in ("XAU", "XAU/USD", "GOLD", "cGOLD", "gold"):
            self.assertEqual(normalize_oracle_symbol(alias), "XAU/USD")
        for alias in ("XAG", "XAG/USD", "SILVER", "cSILVER"):
            self.assertEqual(normalize_oracle_symbol(alias), "XAG/USD")
        with self.assertRaises(ValueError):
            normalize_oracle_symbol("AAPL")

    def test_chainlink_decimal_scaling(self):
        self.assertEqual(scale_price_to_usd18(GOLD_ANSWER_8, 8), 3596940000000000000000)
        self.assertEqual(scale_price_to_usd18(35969400000000, 10), 3596940000000000000000)
        self.assertEqual(scale_price_to_usd18(3596940000000000000000, 18), 3596940000000000000000)
        with self.assertRaises(ValueError):
            scale_price_to_usd18(0, 8)

    def test_pyth_exponent_scaling(self):
        self.assertEqual(scale_pyth_price_to_usd18(359694000000, -8), 3596940000000000000000)
        self.assertEqual(scale_pyth_price_to_usd18(359694, 4), 359694 * (10 ** 22))
        with self.assertRaises(ValueError):
            scale_pyth_price_to_usd18(1, -30)
        with self.assertRaises(ValueError):
            scale_pyth_price_to_usd18(1, -20)

    def test_reserve_valuation_math(self):
        res = compute_reserve_valuation_usd(GOLD_OUNCES, SILVER_OUNCES, GOLD_PRICE, SILVER_PRICE)
        self.assertEqual(res["gold_usd"], 359694.0)
        self.assertEqual(res["silver_usd"], 1045.5)
        self.assertEqual(res["total_usd"], 360739.5)

    def test_oracle_defaults_have_both_metals(self):
        for network in ("robinhood-mainnet", "robinhood-testnet", "localhost"):
            cfg = ORACLE_CONFIG[network]
            self.assertIn("XAU/USD", cfg["chainlink"])
            self.assertIn("XAG/USD", cfg["chainlink"])
            self.assertIn("XAU/USD", cfg["pyth_price_ids"])
            self.assertIn("XAG/USD", cfg["pyth_price_ids"])
        self.assertTrue(PYTH_XAU_USD_PRICE_ID.startswith("0x"))
        self.assertTrue(PYTH_XAG_USD_PRICE_ID.startswith("0x"))
        self.assertIn("PreciousMetalsOracle", PREPACKAGED_ABIS)


@unittest.skipUnless(
    _local_rpc_up() and all(_artifact(n) for n in (
        "PreciousMetalsOracle", "MockPriceFeed", "MockPyth", "MockAsset", "CommunityTrust", "CommunityTrustFactory"
    )),
    "Requires local Ganache RPC and compiled contract artifacts (node compileTrust.cjs)"
)
class TestOracleOnChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helper = Web3Helper()
        if os.getenv("ROBINHOOD_CHAIN_RPC_URL"):
            cls.helper.connect()
        cls.account = cls.helper.get_account()
        cls.w3 = cls.helper.w3

        cls.gold_feed = cls.deploy("MockPriceFeed", GOLD_ANSWER_8, 8, "XAU / USD")
        cls.silver_feed = cls.deploy("MockPriceFeed", SILVER_ANSWER_8, 8, "XAG / USD")
        cls.mock_pyth = cls.deploy("MockPyth")
        cls.oracle = cls.deploy("PreciousMetalsOracle", cls.mock_pyth, 3600)

        # Configure Chainlink feeds on the oracle adapter (owner = deployer)
        asyncio.run(cls.helper.configure_precious_metals_oracle(
            cls.oracle, xau_feed=cls.gold_feed, xag_feed=cls.silver_feed
        ))

        # Deploy a real CommunityTrust and hold tokenized gold/silver reserves in it
        factory_addr = cls.deploy("CommunityTrustFactory")
        factory = cls.w3.eth.contract(address=factory_addr, abi=_artifact("CommunityTrustFactory")["abi"])
        cls.send_tx(factory.functions.createTrust("Oracle Reserve Trust", [cls.account.address], 1))
        cls.trust_address = factory.functions.allTrusts(0).call()

        cls.cgold = cls.deploy("MockAsset", "Community Gold", "cGOLD")
        cls.csilver = cls.deploy("MockAsset", "Community Silver", "cSILVER")
        gold_token = cls.w3.eth.contract(address=cls.cgold, abi=_artifact("MockAsset")["abi"])
        silver_token = cls.w3.eth.contract(address=cls.csilver, abi=_artifact("MockAsset")["abi"])
        cls.send_tx(gold_token.functions.mint(cls.trust_address, int(GOLD_OUNCES * 10**18)))
        cls.send_tx(silver_token.functions.mint(cls.trust_address, int(SILVER_OUNCES * 10**18)))

    @classmethod
    def send_tx(cls, func):
        tx = func.build_transaction({
            'from': cls.account.address,
            'nonce': cls.w3.eth.get_transaction_count(cls.account.address),
            'gasPrice': int(cls.w3.eth.gas_price * 1.1),
            'gas': int(func.estimate_gas({'from': cls.account.address}) * 1.25),
            'chainId': cls.w3.eth.chain_id
        })
        signed = cls.w3.eth.account.sign_transaction(tx, private_key=cls.account.key)
        raw = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
        tx_hash = cls.w3.eth.send_raw_transaction(raw)
        receipt = cls.w3.eth.get_transaction_receipt(tx_hash)
        assert receipt.status == 1, f"Transaction failed: {tx_hash.hex()}"
        return tx_hash

    @classmethod
    def deploy(cls, name, *args):
        art = _artifact(name)
        contract = cls.w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
        constructor = contract.constructor(*args)
        tx = constructor.build_transaction({
            'from': cls.account.address,
            'nonce': cls.w3.eth.get_transaction_count(cls.account.address),
            'gasPrice': int(cls.w3.eth.gas_price * 1.1),
            'gas': int(constructor.estimate_gas({'from': cls.account.address}) * 1.25),
            'chainId': cls.w3.eth.chain_id
        })
        signed = cls.w3.eth.account.sign_transaction(tx, private_key=cls.account.key)
        raw = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
        tx_hash = cls.w3.eth.send_raw_transaction(raw)
        receipt = cls.w3.eth.get_transaction_receipt(tx_hash)
        assert receipt.status == 1, f"Deployment failed for {name}: {tx_hash.hex()}"
        return receipt.contractAddress

    def test_chainlink_oracle_price_reading(self):
        gold = asyncio.run(self.helper.get_oracle_price("XAU/USD", oracle_address=self.oracle))
        silver = asyncio.run(self.helper.get_oracle_price("cSILVER", oracle_address=self.oracle))
        self.assertEqual(gold["price"], GOLD_PRICE)
        self.assertEqual(gold["source"], "chainlink")
        self.assertFalse(gold["stale"])
        self.assertEqual(silver["price"], SILVER_PRICE)
        self.assertEqual(silver["source"], "chainlink")
        self.assertFalse(silver["stale"])

    def test_direct_chainlink_feed_reading(self):
        # Direct feed reading (no adapter) when XAU_USD_FEED is configured
        os.environ["XAU_USD_FEED"] = self.gold_feed
        os.environ.pop("PRICE_ORACLE_ADDRESS", None)
        try:
            gold = asyncio.run(self.helper.get_oracle_price("GOLD"))
            self.assertEqual(gold["price"], GOLD_PRICE)
            self.assertEqual(gold["source"], "chainlink")
        finally:
            os.environ.pop("XAU_USD_FEED", None)

    def test_dynamic_trust_reserve_valuation_matches_onchain(self):
        valuation = asyncio.run(self.helper.get_trust_reserve_valuation(
            self.trust_address,
            gold_token=self.cgold,
            silver_token=self.csilver,
            oracle_address=self.oracle
        ))
        self.assertEqual(valuation["gold"]["ounces"], GOLD_OUNCES)
        self.assertEqual(valuation["silver"]["ounces"], SILVER_OUNCES)
        self.assertEqual(valuation["gold"]["usd_value"], 359694.0)
        self.assertEqual(valuation["silver"]["usd_value"], 1045.5)
        self.assertEqual(valuation["total_usd_value"], 360739.5)
        self.assertFalse(valuation["any_stale"])

        onchain = asyncio.run(self.helper.get_onchain_reserve_valuation(
            self.trust_address, self.oracle, self.cgold, self.csilver
        ))
        self.assertAlmostEqual(onchain["total_usd"], valuation["total_usd_value"], places=2)

    def test_price_changes_revalue_reserves_dynamically(self):
        gold_feed = self.w3.eth.contract(address=self.gold_feed, abi=_artifact("MockPriceFeed")["abi"])
        try:
            self.send_tx(gold_feed.functions.setAnswer(400000000000))  # $4,000.00 / oz
            valuation = asyncio.run(self.helper.get_trust_reserve_valuation(
                self.trust_address,
                gold_token=self.cgold,
                silver_token=self.csilver,
                oracle_address=self.oracle
            ))
            self.assertEqual(valuation["gold"]["price_usd"], 4000.0)
            self.assertEqual(valuation["total_usd_value"], 401045.5)
        finally:
            self.send_tx(gold_feed.functions.setAnswer(GOLD_ANSWER_8))

    def test_stale_price_detection(self):
        gold_feed = self.w3.eth.contract(address=self.gold_feed, abi=_artifact("MockPriceFeed")["abi"])
        os.environ["XAU_USD_FEED"] = self.gold_feed
        os.environ.pop("PRICE_ORACLE_ADDRESS", None)
        try:
            self.send_tx(gold_feed.functions.setUpdatedAt(int(time.time()) - 7200))
            # On-chain adapter reverts on stale rounds; direct feed read flags staleness.
            with self.assertRaisesRegex(Exception, "Stale Chainlink price"):
                asyncio.run(self.helper.get_oracle_price("XAU/USD", oracle_address=self.oracle))
            gold = asyncio.run(self.helper.get_oracle_price("GOLD"))
            self.assertTrue(gold["stale"])
            self.assertEqual(gold["price"], GOLD_PRICE)
        finally:
            os.environ.pop("XAU_USD_FEED", None)
            self.send_tx(gold_feed.functions.setUpdatedAt(int(time.time())))

    def test_mcp_oracle_tools(self):
        import mcp_server
        tool_names = {t["name"] for t in mcp_server.TOOLS}
        self.assertIn("get_oracle_price", tool_names)
        self.assertIn("get_trust_reserve_valuation", tool_names)

        gold = json.loads(asyncio.run(mcp_server.dispatch_tool(
            "get_oracle_price", {"symbol": "cGOLD", "oracle_address": self.oracle}
        )))
        self.assertEqual(gold["symbol"], "XAU/USD")
        self.assertEqual(gold["price"], GOLD_PRICE)
        self.assertEqual(gold["source"], "chainlink")

        valuation = json.loads(asyncio.run(mcp_server.dispatch_tool(
            "get_trust_reserve_valuation", {
                "trust_address": self.trust_address,
                "gold_token": self.cgold,
                "silver_token": self.csilver,
                "oracle_address": self.oracle
            }
        )))
        self.assertEqual(valuation["total_usd_value"], 360739.5)

    def test_pyth_price_reading(self):
        mock_pyth = self.w3.eth.contract(address=self.mock_pyth, abi=_artifact("MockPyth")["abi"])
        self.send_tx(mock_pyth.functions.setPrice(
            bytes.fromhex(PYTH_XAU_USD_PRICE_ID[2:]), 359694000000, -8
        ))
        self.send_tx(mock_pyth.functions.setPrice(
            bytes.fromhex(PYTH_XAG_USD_PRICE_ID[2:]), 4100000000, -8
        ))
        oracle = self.w3.eth.contract(address=self.oracle, abi=_artifact("PreciousMetalsOracle")["abi"])
        asset = lambda s: s.encode().ljust(32, b"\x00")
        try:
            self.send_tx(oracle.functions.setPythFeed(asset("XAU/USD"), bytes.fromhex(PYTH_XAU_USD_PRICE_ID[2:])))
            self.send_tx(oracle.functions.setPythFeed(asset("XAG/USD"), bytes.fromhex(PYTH_XAG_USD_PRICE_ID[2:])))
            gold = asyncio.run(self.helper.get_oracle_price("XAU/USD", oracle_address=self.oracle))
            silver = asyncio.run(self.helper.get_oracle_price("XAG/USD", oracle_address=self.oracle))
            self.assertEqual(gold["price"], GOLD_PRICE)
            self.assertEqual(gold["source"], "pyth")
            self.assertEqual(silver["price"], SILVER_PRICE)
            self.assertEqual(silver["source"], "pyth")
        finally:
            # Restore Chainlink feeds for the remaining tests
            asyncio.run(self.helper.configure_precious_metals_oracle(
                self.oracle, xau_feed=self.gold_feed, xag_feed=self.silver_feed
            ))


if __name__ == "__main__":
    unittest.main()
