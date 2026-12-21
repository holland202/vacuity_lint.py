# P-OBS001-1 | Frozen sample 1

Chad approved A1 (865ff6cde65aa39a4337da55d8ec70940a6b16f8).
ChatGPT, 2026-12-20 local. First GitHub API page received 2026-12-21 00:27:53 UTC.
Search returned 100 entries, incomplete_results false. Decode frame.json.gz.b64
with base64 -d followed by gzip -dc. Original JSON SHA-256
9a22d008737dec431d9beda1586cb87267c82dfb4c009dcc24c288e0eeb29555.

```
GET /search/repositories?q=language%3APython+stars%3A%3E%3D1000+archived%3Afalse+fork%3Afalse&sort=stars&order=desc&per_page=100&page=1
```

All 100 default branches pinned. First 40 have distinct Git tree IDs.
No Rattle, mirrors or scanner fixtures identified in the screened prefix.
The 41 rate-limited branch lookups were resolved via GitHub connector.
Columns are rank, repo, branch, ID, stars, commit and optional tree
(dash when unavailable outside the screened prefix). No star ties.

## Selected ranks and harness IDs

A shell script is a separate repository script, including one invoked
through a package task or running repository tests with pytest.
Inline workflow commands alone do not qualify. Source paths below start in
.github/workflows unless otherwise indicated. A script can fail a job even
when a separate attempt is allowed. Eligibility here is at repository level.

- 1 test_of_push_and_pull.yml:32 → scripts/github_pull_request.sh:49 → scripts/validate/links.py
- 6 bootstrap-installer.yml:134 → scripts/run_tests.sh:405 → scripts/run_tests_parallel.py
- 12 platform-single-container-docker.yml:410 → .github/scripts/platform-single-container-smoke.sh:705 → autogpt_platform/single-container/probe.py
- 14 smoke-stacks.yml:38 → cli/package.json:26–29 → scripts/smoke-domains.sh:68 → search.py
- 18 docker_test.yml:74 (retry) → scripts/ci/test_docker_images.sh:73–77 → scripts/ci/check_authentication.py
- 26 mobile.yml:266 → mobile/native/ios/build.sh:5 → build.py
- 32 _s390x-test.yml:178,255 → .ci/pytorch/test.sh:490 → test/run_test.py
- 33 test-redistribute.yml:41 → scripts/test.sh:7 → pytest tests and scripts/tests
- 37 .buildkite/test_areas/disaggregated.yaml:18 → .buildkite/scripts/check-kv-connectors.sh:64–67 → tools/kv_connector_lock.py
- 40 searxng-image.yml:79 → .github/scripts/validate-searxng-image.sh:38–58 → docker/searxng/validate_image.py

**Exclusions.** Static screening of workflow and script wiring. No qualifying
chain located for ranks 2–5, 7–11, 13, 15–17, 19–25, 27–31, 34–36, 38–39.
In particular 8 has a shellcheck glob, 27 lists permitted commands, and 29
asserts package membership. Those references alone do not invoke the script.
Indirect or generated wiring may have been missed. Screening stopped at 40.
No replacements after scanning. Use pinned GitHub source archives, materializing
regular Python files under sample/<rank> for static analysis only. Archive
exports can omit paths. Preserve errors and link omissions. No vendor code runs.

```text
1 public-apis/public-apis master 54346799 505674 7551f6995220a668f7720d8f128ccc698379fbde 5a2ef22e33a9bdd37cbd3fdfd00fc18b4d834279
2 EbookFoundation/free-programming-books main 13491895 404042 43334dd3fcb0f13018bbada1c07f2e852d0b6a57 e0f4b794bab0ce767714805b29fa7aa2a2856f11
3 donnemartin/system-design-primer master 83222441 380898 ae9bbd7b02d90b9866215de185217d33f39ab733 9c8ac8640a49cfae54d38b4932a825796a2468c5
4 vinta/awesome-python master 21289110 341338 88d23107dff867173667f8073613d7345b99f07a f5e42809a28846f2a553f659e130d6dd146485c3
5 practical-tutorials/project-based-learning master 88011908 291920 76b54ca2269b9515d409403b625c4f42b258f6bd 2dbf71084e00ccc069d14c2a6af95e88513ada25
6 NousResearch/hermes-agent main 1024554267 274875 5ed9f859d02d6cf711a23576700905dc7d913ae4 813cb111bb7ee22e886f7a1337e0891ab410efe6
7 TheAlgorithms/Python master 63476337 226882 9059f70e80e3be3c987b9e7c20d63f5053b0d440 9528aede747f160a4f3012214f65203000f0f61e
8 yt-dlp/yt-dlp master 307260205 217074 5069ada7332af7fa0f9ac3c770f402489621cbd7 fc6f60ee00d5044fa81823c2ae2673ae6e1a20e2
9 anthropics/skills main 1061953414 210244 c82f95bc9d46711013adb11f692bcd915f559ce0 8362535156441f6c6a533c8549daffd80b24cae1
10 microsoft/markitdown main 888092115 203145 3ad018d01cdd2227f8e0942c18b199df547503b5 7a6a47235ecb854314b67f576ca5906c7c2ff8a2
11 521xueweihan/HelloGitHub master 58028038 196687 10518f58df8ff9af85faab422975f7e124e310d9 336d4d30827ae8bf511b627d2ac6cb6306363a22
12 Significant-Gravitas/AutoGPT master 614765452 188649 4fe1e32e4814e7f5f0984c1188d273627c16398c c730baad35286cdc2b538d655c97e1734c88607c
13 huggingface/transformers main 155220641 170059 810061e9e7a4f93ba6278e33b05e996a84d1a4e8 af4a806564c5ac38f20ea4a9d3a2b22ee5d88e4c
14 nextlevelbuilder/ui-ux-pro-max-skill main 1106996539 166068 379cf5c88b5e7978040eb244b8e1ad684e4e63f6 6616a4e5a5307fadcc6f31fa01d4e948369c46ce
15 AUTOMATIC1111/stable-diffusion-webui master 527591471 165429 82a973c04367123ae98bd9abdf80d9eda9b910e2 fbfcf761e895c1697d4ebde8cdd90ed77855defa
16 langgenius/dify main 626805178 163410 cca31c33ff6d2337b9830ce34e572da8a43b47b6 8f7bdf1ae50c33c0e9570bdbde41385a6f184adc
17 Graphify-Labs/graphify v8 1200597263 163225 2229fd5871a460d383406b889fe3ba1f7108a418 ffb5f6d1105f8c35325d4a75cd06bf7e70d4a625
18 langflow-ai/langflow main 599320067 157403 28adacade959d86f06041b86154a5cdefc86b3f1 5ce2c1482b9b3a6e00e0cb93a53808832aff6250
19 github/spec-kit main 1042367133 156394 ef49c03881f773da55019f50bc41156a6334ec43 fbcca221786c556f0b94187c3fddd382a81737b1
20 Comfy-Org/ComfyUI master 589831718 152214 3c786618c44d24ee483cc5a5ca9f943e10a8ee3a 82a76a5587336079adbba9911e007ad6bde7e0fc
21 langchain-ai/langchain master 552661142 150996 bb9a49069fb65ec02701e3b1daae607ffea67172 a47fe3d4815c26012ea0da21f54ef2bf7fa81cee
22 harry0703/MoneyPrinterTurbo main 770153867 150000 fb58a91d99e9c83aca274d632f8ffbd95c318d53 f91068c602f1559ee8ec0a42430e23fc1c29aa83
23 Shubhamsaboo/awesome-llm-apps main 793375104 148699 c0611cf2d701b9360e4230a5da68e4f29770bb21 c021016f98400c213423e6e14ca366005e175480
24 ytdl-org/youtube-dl master 1039520 141820 41b8560994f9c9a6d1591cd48e0b5d768634b100 9892b6e5a1a43d2882c34f156c61b8420607c405
25 krahets/hello-algo main 561730219 133425 0bea0c4ca7194210900ae5a0298c18bd66341990 10c39d9c7d3ca93e394d0b78cc08a77273f2c886
26 debpalash/VoiceStudio main 1206390571 131487 9a4bdeb85c02bdc60c7f1378c03da728a2177d3e d2d43d5a6d997fc88a0825fd66471b9aee532fc4
27 browser-use/browser-use main 881458615 123998 68dd14f0b5203a086dac0f50acee6b3322e4bd7f 1be6bae92fcbf02e5f9d3015ec79ab8cce0e300f
28 sherlock-project/sherlock master 162998479 123666 0c2ed94058b37b79241c0d9668eb842ca6de0c0a f203a6fd53cbb32a9a932f1265230fd4390d9428
29 Panniantong/Agent-Reach main 1165277268 122487 3bf3f00078d32d023b3ee150906e7cd006312e8a b1cb50c2594e2749f1301aa5baf44aa7a2b31c08
30 openai/whisper main 537603333 115211 86098128c0b4f24f0e2aa2994de830614b474227 f7b3cb8e12a2e84dccacc4c858c33d5a9c114688
31 D4Vinci/Scrapling main 872119017 110079 dc33a21e0a5cb56ec7dfeff11b819b73ad4d6bb8 6f1f1a08986b2af0ef5a41a143b94297534d2ad0
32 pytorch/pytorch main 65600975 106205 2a659a6cec501cdbac221e14a8d551f2cd7b31b3 0ed61543dc3e8ae49b147cf567e615947f455b34
33 fastapi/fastapi master 160919119 105597 48f3584d8bf2326e26b5ccd4fc26156a49e6937b 15d2abfd3d7a0db5a33ff27fd51d8be2270042a7
34 deepseek-ai/DeepSeek-V3 main 908531752 105052 9b4e9788e4a3a731f7567338ed15d3ec549ce03b 393a9d87f8377722db31b278ef778412fcf24462
35 karpathy/autoresearch master 1174820787 102656 228791fb499afffb54b46200aca536f79142f117 04fa7a1a3ad211e97d894bb42df7698dae5d92ba
36 hacksider/Deep-Live-Cam main 695864515 99767 b8ecb07079e4659ba186cd1a1b47b483b2081b94 b620ddc7ee431ae03ddb53f521d4853a8f2841de
37 vllm-project/vllm main 599547518 99208 b7ea27e9813d1e0e63ca8918268dd2a13e8398ec 0811010659efee558661d822f02c7cf504a5f392
38 nvbn/thefuck master 33614304 98298 c7e7e1d884d3bb241ea6448f72a989434c2a35ec 6e18ba8ba280e57e978cd6df15827b2863079712
39 3b1b/manim master 32689863 97968 fafa083a4fb274bba9cabde0b6e2f50ba6da0622 042ee464b88d97b57dbb30fc1d9885cf2d634723
40 odysseus-dev/odysseus dev 1255180606 96496 dd598be210ae1a919c84af3dfefbc12ddb60dd40 f8865d3bee9e3e2e82fafdb6efb60e711478e007
41 PaddlePaddle/PaddleOCR main 262296122 94741 5cf92330404ea5860077b488557bdce2268e980e 4dd0e1f76eca4a0c591bd7d8f1fa7631a48306c6
42 home-assistant/core dev 12888993 93046 5532f0077291e0f97f39dcd255866081d9d32683 f3f9a707f22ef365e73fe81778443c993a696235
43 datawhalechina/hello-agents main 1052050442 90265 8e7cfaac1449512e12d85d8bf10271bfa39a8b9e 01f3692a6bc2a4f82fb5e20d321b94910d60791b
44 django/django main 4164482 90263 75c356457b9c742933124e6dc2eb7422135c5c30 bad0b8f9e9516a4e1e8d09499066fc762fdfb799
45 OpenMontageInc/OpenMontage main 1195360525 90024 4daa0566053be270ee6109dee0b0c940bcce7301 1f70b39b35cdc7c6de3c7a6bc18528146e5e1240
46 unclecode/crawl4ai main 798201435 89243 67b33bd827ca110c171d1e28100c26c03de0946f 85ac3d0c4dd091a77d4d623d918a6977ebaa6462
47 666ghj/MiroFish main 1104332987 88518 7657031ac01184afe2cb220f5ee3545573b5e843 dcc88f9b1da4145a06769a7f979d50d77e1dba25
48 bregman-arie/devops-exercises master 212639071 87196 9e49ef97f16377d901db01f3562187394828ca6a c25aaad53d4ee1ddc2ccae4d99597fd3fdd6e7d0
49 bytedance/deer-flow main 979115477 86650 809b2cb1d219deaa5e65bbc6028aa5bd12c078a8 f00b10b1997f9963c0b8e65665395ca3ab046cbb
50 mvanhorn/last30days-skill main 1140843380 86186 827d1080b3dfde26158dc8705176d3dfbef8061c 181c38178a7dc0f2b9fff126768118b0e26a75cd
51 hugohe3/ppt-master main 1113573066 85821 54e7cf09fe9ce31d82360ab84c9e54a20865c460 ff428995bec9ba105eb95f1bb98f460a97d83ed3
52 opendatalab/MinerU master 765083837 85474 b9dce50fb3e5abd057003d83032cc7728e776df7 d9d472906196ef6eda1cb41689d8cb3ff8941b3f
53 fighting41love/funNLP master 145553672 85144 29f4ac896f11058e87e10968569f999c69679b6f b238fbb34befe23a35d77c2bd0437daf8e60e9d9
54 unslothai/unsloth main 725205304 84796 a7faac2628eec139f9b3a403342ed7a758c95679 b834a45c52f7495bf6ce1652a7a3ed4cfff86f10
55 rohitg00/ai-engineering-from-scratch main 1185590488 83758 33726353c8f555baa3bc2800ae3e5a920983af5a 2c246c066fd1d83aa3cdbc0b55c51db27a7dfc62
56 swisskyrepo/PayloadsAllTheThings master 71220757 83716 22a2a5f0a3016efd5ecf83d77512d5db2d01ce0a -
57 d2l-ai/d2l-zh master 101138315 83068 e6b18ccea71451a55fcd861d7b96fddf2587b09a 23843daf4e7bfd5337aa49f7abc2f60902f15576
58 blader/humanizer main 1136666433 82896 772ddef05eaca885ea74a24eb3ff56c96a200a3b e10d48c129d048e29817c79ff46e0f28863ac934
59 Z4nzu/hackingtool master 254832799 82831 0bd4a71553e6c8db5a33fe3dc52f30b2b732a4ce e3e04b70fdac79c20cd79c1880f0a43458dd63c3
60 headroomlabs-ai/headroom main 1129940957 82393 33b1fbfd908631b030f1267ac5aa5b04977f6bd5 a81a086fe44fcae89b89bc1f8f35a3d059e3cff8
61 ComposioHQ/awesome-claude-skills master 1078079172 81978 be2a406907dbc61b73e6827ded415c96139d13a2 -
62 abi/screenshot-to-code main 718741813 81869 f2e5bbdd1dd5d93c259548d9bccf54e2a5f06a30 -
63 shareAI-lab/learn-claude-code main 1010681419 81853 448c75bb596917ad196cc1fb7558f459c5c50fdd -
64 usestrix/strix main 1032808806 81367 352d8da049f565b261fb0d9c90e52542358e51be -
65 Alishahryar1/free-claude-code main 1144520675 81299 7e5a7399f812ec1436253a98dcf43617ed5ef8dd -
66 Asabeneh/30-Days-Of-Python master 222751131 81062 50c11a80a6e3924a7be58c89f409697e12cb4d70 -
67 ZhuLinsen/daily_stock_analysis main 1131513930 77739 793ab637ea63d504260c4c7beae4385996dcc7c3 -
68 tensorflow/models master 51117837 77620 f761fcabed39e0bb8e7cf9110717b7bd022772ea -
69 jingyaogong/minimind master 834369920 77603 6c774d858ac7069e89c45c9968420438df8d0bb8 -
70 python/cpython main 81598961 76882 865a3afdcdc3746a9fee7141c9e4a8fda9340c63 -
71 ai-job-search-dev/ai-job-search master 1185389803 76680 54c0e22350adba0f9a3638ebcc398650903d7258 -
72 openbq-org/OpenBB develop 323048702 76671 97d575ea360144bafb71e986040f27f9df5d6cef -
73 hiyouga/LlamaFactory main 646410686 76636 6f0ec85c4aca070985c00aaf9f4984f6d84bc759 -
74 apache/superset master 39464018 76040 39b2ea5fbe502a36e5c3092c5404d58ff77ec627 -
75 hindsightai/hindsight main 1086419061 75375 8fab6bae82c5f10056434c5b014df2dbd7fc7b5c -
76 josephmisiti/awesome-machine-learning master 21872392 75036 6353f568764ebb540ba284560fbadcec0ff34db8 -
77 HKUDS/CLI-Anything main 1176011916 74983 34f519533bc175d2fe287ab8316b0dd99bb9cc43 -
78 asgeirtj/system_prompts_leaks main 976921297 74955 458e7ece122c924e38b5066abe90cf78eb37a348 -
79 pallets/flask main 596892 73685 49943b5a94413a530761350f04e896f76e8d620e -
80 docling-project/docling main 826168160 72226 f3fc4a6b0b9ee10b50decbf555454975cfb5cb8f -
81 ansible/ansible devel 3638964 71862 8d6e64f2b9fe2c8177b9951dac499df04227ea64 -
82 FoundationAgents/MetaGPT main 660551251 71825 11cdf466d042aece04fc6cfd13b28e1a70341b1f -
83 binary-husky/gpt_academic master 616372661 71791 d6bde0fa54373309bd05823a49bda8da019d2c77 -
84 mem0ai/mem0 main 656099147 70761 01e71093f862b7a76d83384433f7be3a955da06e -
85 scikit-learn/scikit-learn main 843222 68633 3426b1c6a974eff135d8a36291f96203fad0a4db -
86 HKUDS/DeepTutor main 1124219907 68413 37d9d984683e014a17c01751baf391dbe2933eec -
87 labmlai/annotated_deep_learning_paper_implementations master 290091948 67868 db59a04a8a2c6af922f1656f8c0fd113dd9a51b8 -
88 ayghri/i-have-adhd main 1238120057 67248 658a9d0ff51e087300d864d8fa3569426337f997 -
89 xtekky/gpt4free main 620936652 67238 23fc2ab28b6d78ae97e1a77b78524171118ba9e0 -
90 commaai/openpilot master 74627617 66371 9633d1bc5ad4b7a80152c966cda7fea1842be93a -
91 scrapy/scrapy master 529502 65962 585bfeca02fe6a089d431439958ff8b7c7ac610c -
92 karpathy/nanoGPT master 582822129 65759 3adf61e154c3fe3fca428ad6bc3818b27a3b8291 -
93 Gathin23/cleanyourtv main 1423101235 65686 2dddc26058c59f5b308a4064d20b17be1346b105 -
94 BerriAI/litellm main 671269505 65399 10188bd6ccd49c199400dd36f985b48aaccac2af -
95 virattt/ai-hedge-fund main 896144595 65197 4b9a91e472baa05fe7c6fed0804fee8370b2fdb0 -
96 bilibili/GPT-SoVITS main 743230067 64854 6d51ffceafbf240145619af4c92408a6e54b7924 -
97 keras-team/keras master 33015583 64500 de7508ed6fe112450cf9139088ee1c0795976ffc -
98 ultralytics/ultralytics main 535360445 64402 e64ea9ee22460eca3a8b88a8b49f44da03004eac -
99 jamiepine/voicebox main 1141782198 63335 3448b18eb769349bf64a1e54737aa368a1446678 -
100 crewAIInc/crewAI main 710601088 62088 2bb1c263cc929d83139bf4935ed4142f838515e2 -
```
