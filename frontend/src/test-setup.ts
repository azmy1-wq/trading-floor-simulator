import "@testing-library/jest-dom/vitest";
import { configure } from "@testing-library/react";

// The first render of a page can take more than the default second on a busy computer.
configure({ asyncUtilTimeout: 3000 });
