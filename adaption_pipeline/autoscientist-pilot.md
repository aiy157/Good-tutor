# Filo Student · Adaption hosted validation และ AutoScientist

24 ธ.ค. 2026 · ผู้ใช้เลือก **DeepSeek V4.1 Flash** สำหรับทดสอบ Filo บน Adaption ด้วยเครดิตของบัญชี ไม่มีการรันโมเดลในเครื่อง เว็บเดิมยังใช้ Gemma 4 31B และ Prompt A ผู้ใช้จะเลือกโมเดลฝึกแยกต่างหาก ยังไม่ได้อัปโหลดข้อมูลหรือสร้าง training job

## รุ่นที่ทดสอบผ่าน Adaption ได้

ตรวจ `GET /api/v1/models?type=hosted` ด้วย key โครงการ ได้ HTTP 200 รายการขึ้นกับสิทธิ์ของบัญชี ดู [ราคาและชนิด input](https://docs.adaptionlabs.ai/inference-stacks/models/) และ [Chat Completions](https://docs.adaptionlabs.ai/api/resources/chat/subresources/completions/methods/create)

| ลำดับ | รุ่นตามบัญชี | Hosted ID | สถานะ |
|---:|---|---|---|
| 1 | Gemma 4 26B A4B Instruct | `gemma-4-26b-a4b-it` |  |
| 2 | Gemma 4 31B Instruct | `gemma-4-31b-it` |  |
| 3 | GLM 5.3 Flash | `glm-5.3-flash` |  |
| 4 | GLM 5.2 | `glm-5.2` |  |
| 5 | Qwen 3.5 397B | `qwen3.5-397b` |  |
| 6 | Qwen 4 35B A3B | `qwen4-35b-a3b` |  |
| 7 | Nemotron-SEA-LION-v4.8-120B-A12B | `nemotron-SEA-LION-v4.8-120b-a12b` |  |
| 8 | Qwen-SEA-LION-v5-397B-A17B-Plus | `qwen-SEA-LION-v5-397b-a17b-plus` |  |
| 9 | DeepSeek V4.1 Flash | `deepseek-v4.1-flash-1017` | **เลือกทดสอบ** |

## โมเดลฝึกใน AutoScientist

ตรวจ `GET /api/v1/autoscientist/models` ได้ HTTP 200 ทั้ง 17 รุ่นด้านล่างคือรายการจากบัญชี ซึ่งอาจต่างจากตัวเลือกเมื่อกรองตามประเภทและขนาดของ dataset ยังไม่พบ DeepSeek รุ่นที่เลือกในกลุ่มนี้

| Training ID | Methods | Training types |
|---|---|---|
| `google/gemma-3-4b-pt` | sft | lora, full |
| `google/gemma-4-31B-it` | sft, dpo | lora, full |
| `google/gemma-4-31B-it-VLM` | sft, dpo | lora |
| `openai/gpt-oss-120b` | sft, dpo | lora |
| `openai/gpt-oss-20b` | sft, dpo | lora |
| `meta-llama/Llama-3.3-70B-Instruct-Reference` | sft, dpo | lora, full |
| `meta-llama/Llama-4-Scout-17B-16E-Instruct` | sft, dpo | lora |
| `mistralai/Mixtral-8x7B-Instruct-v0.1` | sft, dpo | lora, full |
| `nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16` | sft, dpo | lora |
| `nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16` | sft, dpo | lora |
| `Qwen/Qwen3-4B-Base` | sft, dpo | lora, full |
| `Qwen/Qwen3.5-122B-A10B` | sft, dpo | lora |
| `Qwen/Qwen3.5-2B` | sft, dpo | lora, full |
| `Qwen/Qwen3.5-4B` | sft, dpo | lora, full |
| `Qwen/Qwen3.5-9B` | sft, dpo | lora |
| `Qwen/Qwen3.6-27B` | sft, dpo | lora, full |
| `Qwen/Qwen3.6-35B-A3B` | sft, dpo | lora |

ใน [AutoScientist](https://docs.adaptionlabs.ai/runbooks/autoscientist-app-walkthrough) เลือก All sizes เพื่อพิจารณาทุกรุ่นที่ใช้ได้ ตรวจ Model name ในขั้น 4 และค่าใช้จ่ายในขั้น 5 ก่อนยืนยัน [ตารางขั้นต่ำ](https://docs.adaptionlabs.ai/autoscientist/supported-models/) ระบุ SFT ทั่วไปอย่างน้อย 1,000 แถว และ 10,000 ในบางรุ่น เช่น Gemma 4 31B text ต้องตรวจรุ่นที่รับข้อมูล text-only ขนาด 2,160 แถวอีกครั้งก่อนเลือก

## ชุดข้อมูลที่ล็อกไว้

| ไฟล์ | ขนาด | ใช้เมื่อไร |
|---|---:|---|
| [train.csv](data/sft_v2/train.csv) | 720 กลุ่ม / 2,160 แถว | ไฟล์เดียวที่จะใช้ฝึกหลังผ่านเงื่อนไขด้านล่าง |
| [validation.jsonl](data/sft_v2/validation.jsonl) | 80 กลุ่ม / 240 แถว | ใช้ทดสอบผ่าน API ทีละโจทย์ เก็บเฉลยแยกไว้ |
| [final.jsonl](data/sft_v2/final.jsonl) | 24 กลุ่ม / 72 แถว | เก็บแยก ใช้ครั้งเดียวหลังล็อกโมเดลและการตั้งค่า |

ใช้ชุดใหม่แทน CSV เดิม 1,260 แถว เพิ่มสุทธิ 900 แถว เก็บชุดเดิมเพื่อทำซ้ำผลเก่า แยกโจทย์ไทยและอังกฤษอย่างละ 1,080 แถวในชุดฝึก ทุกคำถามมี valid, counterfactual และ missing อย่างละหนึ่งแถว รวม 720 แถวต่อเงื่อนไข 45 จาก 720 กรณี missing ว่างจริง อีก 675 กรณีแทนกฎที่จำเป็นด้วยข้อมูลประกอบโดยคง ID และลำดับเดิม สลับตำแหน่งและเลข ID ข้ามโจทย์ ฝึกทั้งการคำนวณและการคัดลอกผลสุดท้ายเป็น JSON ตรง schema

10 หัวข้อมีค่าเฉลี่ยถ่วงน้ำหนักและ Merge Sort ที่ใช้ในเว็บ รวมถึงการซื้อของ การจัดบรรจุ ค่าต่ำสุด สแตก กำลังสอง ค่าปรับ ราคากระเบื้อง และร้อยละ คำตอบ Merge แบบเปรียบเทียบอ้างสองกฎ การต่อรายการอ้างหนึ่งกฎ การสอนผิดเป็นข้อมูลจำลองเพื่อประเมิน Student เท่านั้น ห้ามใช้เป็นเฉลยของ Grader

ตัวอย่างสองภาษาใช้เลขชุดเดียวกัน มีเพียง 360 กลุ่มต้นฉบับใน train แยกทั้งสองภาษาและทั้งสามเงื่อนไขพร้อมกัน validation ใช้แม่แบบเดิมและเลขคนละชุด จึงวัดการประยุกต์ในขอบเขตที่ฝึกเท่านั้น final ใช้ 6 หัวข้อและแม่แบบที่แยกจาก train และ validation ตรวจคำถามหลังแทนตัวเลขเทียบกับชุด Base, probe, A/B และ smoke แล้ว การตรวจนี้ไม่รับประกันว่าโจทย์ต่างความหมายทุกคู่ ห้ามใช้ผลประเมินเป็นตัวอย่างฝึก [Manifest และ SHA-256](data/sft_v2/manifest.json)

## ทดสอบ Filo บน Adaption

[ผล DeepSeek V4.1 Flash](evidence/deepseek-v41-findings.md) ทำครบ 60 ครั้ง ผ่าน 51 ข้อและผ่านครบสามเงื่อนไข 11/20 กลุ่ม เก็บประวัติและคะแนนไว้แล้ว

ใช้ [hosted_validation.py](hosted_validation.py) กับ validation 20 กลุ่มแรก โดยใช้เลขชุดเดียวกันทั้งไทยและอังกฤษ 10 หัวข้อ × 2 ภาษา × 3 สถานะ คิดเป็น 60 คำขอ เก็บเฉลยไว้ฝั่งตัวตรวจ ส่งเฉพาะ Prompt A กับ question และ beliefs ใช้ structured Chat Completions แบบเว็บที่ temperature 0 และ max_completion_tokens 1,200 เก็บผลดิบจากโจทย์สังเคราะห์ บันทึกข้อที่ API ตอบกลับแต่ระบบอ่านไม่ได้เป็น INVALID และไม่ส่งซ้ำ คำขอที่เจอปัญหาเครือข่ายหรือ HTTP หยุดเพื่อให้ตรวจจำนวนครั้งก่อน resume

คำสั่งต่อไปนี้ตรวจแผนและอ่านผลที่มีอยู่โดยไม่ใช้เครดิต

```powershell
$model = 'deepseek-v4.1-flash-1017'
$journal = 'adaption_pipeline/evidence/deepseek-v41-validation-20261224.jsonl'
.\.venv\Scripts\python.exe adaption_pipeline/hosted_validation.py --model $model --dry-run
.\.venv\Scripts\python.exe adaption_pipeline/hosted_validation.py --model $model --status $journal
.\.venv\Scripts\python.exe adaption_pipeline/hosted_validation.py --model $model --review $journal
```

การใช้ `--live NEW.jsonl --max-calls 60` แทน `--dry-run` จะใช้เครดิตจริง `--resume JOURNAL --max-calls N` ทำเฉพาะข้อที่ค้างตามเพดานสะสมของ journal ที่หยุดแล้ว ใช้ `--google-dns` เมื่อจำเป็น ประเมินรุ่นอื่นด้วย input, schema และเกณฑ์เดียวกันเสมอ

## ก่อนฝึก

1. เลือกรุ่นฝึกแยกต่างหาก ตรวจจำนวนแถวขั้นต่ำและราคา ใช้ [raw processing](https://docs.adaptionlabs.ai/autoscientist/run-on-non-adapted-data/) กับ CSV ชุดฝึกไฟล์เดียว map `prompt` และ `completion` ตามชื่อเดิม ห้ามส่ง validation, final หรือข้อมูลผู้เรียนเข้า training
2. เมื่ออนุมัติให้เริ่ม แผนเบื้องต้นคือ instruction SFT + LoRA หนึ่ง iteration ตรวจว่าแพลตฟอร์มคงตัวอย่าง counterfactual และ STUCK ครบ ระบุรุ่นที่เลือกให้ชัดเจนและเก็บ run ID
3. ดู [Training Winrates](https://docs.adaptionlabs.ai/autoscientist/interpreting-results) บน Adaption สำหรับการเปรียบเทียบบนข้อมูลที่แพลตฟอร์มสร้างจากชุดฝึก แยกผลนั้นจากคะแนนการทำตามกฎและการอ้างอิงในข้อสอบ Filo
4. ถ้าต้องการเทียบ Base กับ tuned ด้วยโจทย์ของเรา ต้องตรวจสิทธิ์เรียกทั้งสองรุ่นบน Adaption และยืนยันว่า parent เดียวกันก่อน [ไฟล์ checkpoint](https://docs.adaptionlabs.ai/autoscientist/download-the-model/) หรือ run ID เพียงอย่างเดียวยังยืนยันการเรียกใช้งานผ่าน API ไม่ได้ หากไม่มีเส้นทางดังกล่าว ให้รายงานผลของแพลตฟอร์มแยกไว้
5. `eval_leakage.py --corpus final --dry-run` ตรวจแผน 144 calls เท่านั้น การรัน raw จริงต้องระบุ `--parent-model` ให้ตรงกับ Base ID และใช้ direct Adaption ทั้งคู่ เก็บ final ไว้หลังล็อก checkpoint

## เกณฑ์ตัดสินที่เสนอไว้ก่อนเห็นคะแนน

- เลือก checkpoint ด้วย validation เท่านั้น ต้องผ่านครบสามเงื่อนไขมากกว่า Base โดยไม่เพิ่ม false abstention, invalid JSON หรือคำตอบเมื่อขาดกฎ ตรวจ regression ค่าเฉลี่ยและ Merge ภาษาไทยแยก ถ้าไม่ผ่านให้เก็บผลและคงระบบเดิม
- หลังล็อกการตั้งค่า ประเมิน final ทั้ง 24 กลุ่มแบบจับคู่ รายงานทั้งชนะ เสีย และเสมอ แยก valid, counterfactual, missing, false stops, invalid และ citation errors ตรวจ trace ผิดเลขหรืออ้างกฎผิดแม้ ID ถูกด้วยมือ รวมกรณี invalid ที่อาจมีคำตอบหลุด ถ้าขาดกฎต้องได้ STUCK 24/24 จึงจะผ่านเกณฑ์ด้านนี้ ผลขนาดเล็กเป็นหลักฐานเฉพาะชุดทดสอบ
- หากผลไม่ดีขึ้น รายงานตามจริง ก่อนเปลี่ยนเว็บต้องตรวจ finite schema ของ Student และทดสอบ flow จริงซ้ำ ถ้ายังไม่มี Adaption endpoint ที่ทดสอบแล้ว หรือไม่พร้อมภายใน 26 ธ.ค. 18:00 ICT ให้คง hosted Gemma สำหรับเดโมและแยกผลทดลองออกจากเว็บ ก่อน freeze 27 ธ.ค. 15:30 ICT
