# Browser smoke tests

Install `playwright` and its Chromium browser, then run from `qra/`:

```sh
python -m playwright install chromium
python -m unittest tests.e2e.test_browser_main_flows
```

The test starts an isolated local web process, exercises the provider-consent choice, streams a chat answer through the real browser UI, and builds/runs a Bell-state circuit against the real local simulator API. Chat generation is stubbed so this test never needs a hosted model or network credentials.
