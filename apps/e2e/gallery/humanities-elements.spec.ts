/** Bốn khối Kinh tế – Xã hội – Luật – Sử không tràn khung và đủ tương phản (PR-DS-06). */
import { testElementsFit, testElementsReadable } from "./element-cases";
import { HUMANITIES_ELEMENTS } from "./humanities-elements";

testElementsFit(HUMANITIES_ELEMENTS, "editorial_lines");
testElementsReadable(HUMANITIES_ELEMENTS);
