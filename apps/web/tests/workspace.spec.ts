import {expect, test} from "@playwright/test";

test("landing preview, recorded workspace and export", async ({page})=>{
  await page.goto("/");
  await expect(page.getByRole("heading",{name:/Your tests pass/})).toBeVisible();
  await expect(page.getByText("Confirmed violation", {exact:true})).toBeVisible();
  if(process.env.FALSIFY_SCREENSHOTS) await page.screenshot({path:`${process.env.FALSIFY_SCREENSHOTS}/landing.png`,fullPage:true});
  await page.getByRole("button",{name:"Python source"}).click();
  await expect(page.getByText("wallet.py", {exact:true})).toBeVisible();
  await page.getByRole("link",{name:"Start verifying"}).click();
  await expect(page.getByRole("heading",{name:"Wallet arithmetic"})).toBeVisible();
  await expect(page.getByText("Confirmed violation",{exact:true})).toBeVisible();
  if(process.env.FALSIFY_SCREENSHOTS) {
    await expect(page.getByText("Checking…",{exact:true})).toHaveCount(0);
    await page.screenshot({path:`${process.env.FALSIFY_SCREENSHOTS}/workspace.png`,fullPage:true});
  }
  await page.getByRole("navigation",{name:"Workspace"}).getByRole("button",{name:"Counterexample Lab"}).click();
  await expect(page.getByRole("heading",{name:"Counterexample Lab"})).toBeVisible();
  const download=page.waitForEvent("download");
  await page.getByRole("link",{name:"Download recorded regression"}).click();
  expect((await download).suggestedFilename()).toBe("test_regression.py");
  await page.getByRole("button",{name:"Benchmarks",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Held-out defects found"})).toBeVisible();
});

test("fixture review, live events, results and independent replay", async ({page})=>{
  test.skip(process.env.FALSIFY_E2E_FIXTURES !== "1", "Requires enabled Docker fixture runner");
  test.setTimeout(85000);
  await page.goto("/workspace");
  await page.getByRole("button",{name:"Connect repository",exact:true}).click();
  await page.getByRole("button",{name:"Load fixture"}).click();
  await expect(page.getByRole("heading",{name:"Specifications"})).toBeVisible();
  await page.getByRole("button",{name:"Validate",exact:true}).click();
  await expect(page.getByText("Valid contract for wallet.withdraw")).toBeVisible();
  await page.getByRole("button",{name:"Approve contract"}).click();
  await expect(page.getByText("Contract version approved.")).toBeVisible();
  await page.getByRole("button",{name:"Verification",exact:true}).click();
  await page.getByRole("button",{name:"Run verification"}).click();
  await expect(page.getByText("Audit status: completed")).toBeVisible({timeout:35000});
  await expect(page.getByText("replay completed",{exact:true})).toBeVisible();
  const report = page.waitForEvent("download");
  await page.getByRole("link",{name:"SARIF report"}).click();
  expect((await report).suggestedFilename()).toBe("falsify.sarif");

  await page.getByRole("navigation",{name:"Workspace"}).getByRole("button",{name:"Counterexample Lab"}).click();
  await page.getByRole("button",{name:"Replay counterexample"}).click();
  await expect(page.getByText("Reproduced. Observed 1.")).toBeVisible();
  if(process.env.FALSIFY_SCREENSHOTS) await page.screenshot({path:`${process.env.FALSIFY_SCREENSHOTS}/counterexample.png`,fullPage:true});
  await page.getByRole("button",{name:"Source",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Source",exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Code graph",exact:true}).click();
  await expect(page.getByText("wallet.withdraw_correct",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Specifications",exact:true}).click();
  await page.getByLabel("Existing contract").selectOption("1");
  await page.getByRole("button",{name:"Approve contract"}).click();
  await expect(page.getByText("Contract version approved.")).toBeVisible();
  await page.getByRole("button",{name:"Mutations",exact:true}).click();
  await page.getByRole("button",{name:"Run mutation audit"}).click();
  await expect(page.getByText("FIXTURE EXECUTION",{exact:true})).toBeVisible({timeout:25000});
  await expect(page.getByText(/4 killed \/ 4 eligible/)).toBeVisible();

});

test("mobile layout fits the viewport", async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto("/workspace");
  await expect(page.getByRole("heading",{name:"Wallet arithmetic"})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
