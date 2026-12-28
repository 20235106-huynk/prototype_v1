/** Khối Ngoại ngữ và khối dùng chung không tràn khung và đủ tương phản (PR-DS-07). */
import { testElementsFit, testElementsReadable } from "./element-cases";
import { GENERAL_ELEMENTS, LANGUAGE_ELEMENTS } from "./language-elements";

for (const samples of [LANGUAGE_ELEMENTS, GENERAL_ELEMENTS]) {
  testElementsFit(samples, "clean_cards");
  testElementsReadable(samples);
}
