// `@testing-library/jest-dom` hoists to the workspace root, where it can't
// resolve `vitest` (installed per-workspace). Extend explicitly instead of
// importing the `/vitest` entry point.
import * as matchers from "@testing-library/jest-dom/matchers";
import { expect } from "vitest";

expect.extend(matchers);
