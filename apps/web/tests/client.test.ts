import {describe, expect, it} from "vitest";
import {codeValue, eventSchema, label} from "../app/client";

describe("workspace evidence",()=>{
  it("preserves falsy observations and distinguishes missing values",()=>{
    expect(codeValue(0)).toBe("0");
    expect(codeValue(false)).toBe("false");
    expect(codeValue(undefined)).toBe("—");
  });
  it("validates event cursors before they are rendered",()=>{
    expect(eventSchema.safeParse({id:"1",stage:"job.started",timestamp:1,result:{}}).success).toBe(false);
    expect(eventSchema.safeParse({id:1,stage:"job.started",timestamp:1,result:{}}).success).toBe(true);
    expect(label("VERIFIED_WITHIN_MODEL")).toBe("verified within model");
  });
});
