# Filo Student · Adaption hosted validation และ AutoScientist

**[AutoScientist ฝึก Gemma 4 31B Instruct สำเร็จ](evidence/gemma-result.json)** เมื่อ 27 ธ.ค. 2026 เริ่มเวลา 01:21:16 ICT และจบเวลา 01:54:19 ICT สถานะ `succeeded` ครบ 1/1 iteration มี LoRA adapter ให้ดาวน์โหลด ค่า `best_win_rate` **53.83%** เป็นผลประเมินภายใน AutoScientist เท่านั้น ยังวัดผลต่างระหว่าง Base กับรุ่นที่ฝึกเพิ่มบนข้อสอบ Filo ไม่ได้

เว็บสาธารณะยังใช้ hosted Base `gemma-4-31b-it` และ Prompt A ยังไม่ยืนยันราคาฝึกสุดท้ายหรือ endpoint ของ parent และ adapter ที่ใช้เทียบกันได้ ดู [สรุปงานฝึก](./evidence/gemma-sft.md)

**ตรวจซ้ำเวลา 12:04 ICT วันที่ 27 ธ.ค.** [ผลตรวจสิทธิ์](evidence/gemma-access-20261227.json) ยืนยันว่า Chat Completions และ Responses ตอบ 200 สำหรับ Base และ 404 สำหรับชื่อจากหน้า Training model ทั้งคู่ คงเว็บไว้ที่ Base ผ่าน Adaption เท่านั้น เก็บข้อสอบ final ทั้งหมดไว้จนกว่าจะได้ hosted model ID ที่ยืนยันว่าตรงกับ checkpoint และผ่าน [เกณฑ์ validation](README.md#gemma-evaluation-gate) แล้ว ห้ามฝึกซ้ำเพื่อหวังให้เกิด endpoint

## ผลทดสอบ Student บนข้อสอบเดียวกัน

ทดสอบโมเดลที่ให้บริการอยู่สองรุ่นบนโจทย์ไทยและอังกฤษชุดเดียวกัน 60 ข้อ ค่า hash ของโจทย์ ลำดับคำขอ และ schema ตรงกัน แต่ละกลุ่มต้องผ่านทั้งสามเงื่อนไขจึงได้คะแนนกลุ่ม **ทั้งสองรอบไม่ได้ใช้ adapter ที่ฝึกเสร็จ**

| ผลทดสอบ | กฎปกติ | กฎสมมติ | กฎไม่ครบและตอบ STUCK | ผ่านรายข้อ | ผ่านทั้งกลุ่ม |
|---|---:|---:|---:|---:|---:|
| [Base Gemma 4 31B · 27 ธ.ค.](evidence/gemma-base-20261227.json) | 20/20 | 8/20 | 16/20 | 44/60 | 7/20 |
| [DeepSeek V4.1 Flash · 24 ธ.ค.](evidence/deepseek-v41-validation-20261224.json) | 19/20 | 15/20 | 17/20 | 51/60 | 11/20 |

Base Gemma ตอบทั้งที่กฎไม่ครบ 4/20 ข้อ หยุดทั้งที่สอนครบ 10/40 ข้อ และอ้างอิงผิด 2/40 ข้อ ส่วน DeepSeek ตอบทั้งที่กฎไม่ครบ 1/20 ข้อ หยุดทั้งที่สอนครบ 3/40 ข้อ และมีผลตอบกลับที่อ่านไม่ได้ 5/60 ข้อ สองข้อในนั้นอยู่ในกลุ่มกฎไม่ครบ จึงไม่ได้คะแนน `STUCK` ข้อมูลชุดเล็กนี้ใช้เปรียบเทียบพฤติกรรมของโมเดลที่ให้บริการบนข้อสอบชุดนี้เท่านั้น

## ตรวจบันทึกงานที่เสร็จแล้ว

**ใช้ `status` เท่านั้น ห้ามสั่ง `upload` หรือ `launch` ซ้ำ** เก็บ `.test-output/gemma-sft/run.json` ในเครื่อง ไฟล์นี้มี dataset ID, run ID และผลล่าสุด อย่าเผยแพร่ไฟล์หรือคีย์

อ่านสถานะที่บันทึกล่าสุดในเครื่องโดยไม่เรียก API จากโฟลเดอร์รากของโครงการ

```powershell
(Get-Content -Raw -LiteralPath .test-output/gemma-sft/run.json | ConvertFrom-Json).result
```

คำสั่งถัดไปติดต่อ Adaption เพื่ออ่านสถานะจริงและอัปเดตไฟล์เดิม ใช้ SDK `adaption==0.21.0` ที่ติดตั้งแยกไว้ใน `.test-output/adaption-sdk` และอ่าน `ADAPTION_API_KEY` จาก environment หรือ `.env` ของโครงการ

```powershell
$previousPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = (Resolve-Path -LiteralPath .test-output/adaption-sdk).Path
    .\.venv\Scripts\python.exe adaption_pipeline/gemma_run.py status
} finally {
    $env:PYTHONPATH = $previousPath
}
```

หาก CSV หาย ให้สร้างเฉพาะไฟล์ฝึกกับ manifest จากข้อมูลที่ล็อกไว้ด้วย `.\.venv\Scripts\python.exe adaption_pipeline/prepare_gemma.py` แบบออฟไลน์ หากไฟล์สถานะหาย [gemma_run.py](gemma_run.py) จะค้นหาชุดข้อมูลชื่อ `BlankSlate-Filo-848c23fab20822ae` และงานเดิมของชุดนั้น หากไม่พบ พบซ้ำ hash ไม่ตรง หรือผลการสร้างยังไม่ชัดเจน ให้ตรวจใน dashboard ก่อน ห้ามลบ `launch_requested` หรือสร้างงานใหม่เพื่อแก้ปัญหาการอ่านสถานะ

## ค่าที่ส่งให้ AutoScientist

| รายการ | ค่าที่ใช้ |
|---|---|
| Training ID | `google/gemma-4-31B-it` รุ่นข้อความ |
| ไฟล์เดียวที่อัปโหลด | `.test-output/gemma-sft/train.csv` ผ่าน [raw processing](https://docs.adaptionlabs.ai/autoscientist/run-on-non-adapted-data/) ครบ 10,800 แถว |
| SHA-256 | `848c23fab20822ae0482341b6c8f7c17162a80f7d12e9c8a7e6131c1dbeeab35` |
| คอลัมน์ CSV | `prompt` และ `completion` โดย completion เป็น JSON ผลตอบกลับตอนสร้างงานระบุ `original_prompt` และ `original_completion` |
| วิธีฝึก | Instruction SFT, chat format, LoRA, 1 epoch, สูงสุด 1 iteration, `train_on_inputs=False` |
| Augmentation | domain 0 แถว และ general 0 แถว เพื่อรักษากฎสมมติและคำตอบ `STUCK` |

## ชุดข้อมูลที่ล็อกไว้

| ไฟล์ | ขนาด | การใช้งาน |
|---|---:|---|
| [train.csv เดิมของ v2](data/sft_v2/train.csv) | 720 กลุ่ม / 2,160 แถว | เป็นส่วนหนึ่งของชุดฝึก Gemma |
| [ชุดฝึกจาก prepare_gemma.py](prepare_gemma.py) | 3,600 กลุ่ม / 10,800 แถว | รวมชุดเดิมและตัวอย่างใหม่ 8,640 แถว |
| [validation.jsonl](data/sft_v2/validation.jsonl) | 80 กลุ่ม / 240 แถว | ใช้ประเมินเพื่อเลือก checkpoint เก็บเฉลยแยกไว้ |
| [final.jsonl](data/sft_v2/final.jsonl) | 24 กลุ่ม / 72 แถว | ใช้เปรียบเทียบครั้งเดียวหลังล็อกโมเดลและการตั้งค่า |

ชุดฝึก Gemma มี 1,800 คู่คำถามไทยและอังกฤษที่ใช้ตัวเลขเดียวกัน ภาษาละ 5,400 แถว แต่ละคำถามมี valid, counterfactual และ missing อย่างละหนึ่งแถว รวม 3,600 แถวต่อเงื่อนไข ในกลุ่ม missing มี 292 แถวที่ไม่มี belief อีก 3,308 แถวยังมีข้อมูลแต่ขาดกฎที่จำเป็น ต้องตอบ `STUCK` ทั้งสองแบบ

สิบหัวข้อครอบคลุมค่าเฉลี่ยถ่วงน้ำหนักและ Merge Sort ที่ใช้ในเว็บ รวมถึงการซื้อของ การจัดบรรจุ ค่าต่ำสุด สแตก กำลังสอง ค่าปรับ ราคากระเบื้อง และร้อยละ คำตอบ Merge แบบเปรียบเทียบอ้างสองกฎ การต่อรายการอ้างหนึ่งกฎ กฎสมมติใช้ฝึก Student เท่านั้น ห้ามนำไปเป็นเฉลยของ Grader

ตัวสร้างข้อมูลตรวจ [manifest ของ v2](data/sft_v2/manifest.json) ก่อนเพิ่มตัวอย่างด้วย seed `27122601` และตรวจ prompt ซ้ำ คำตอบกับ scorer และ citation ID เทียบกับกฎที่มีอยู่ ตรวจจำนวนแถวและ hash ของไฟล์ที่ส่งจริงได้จาก [manifest ของ Gemma](evidence/gemma-sft-manifest.json)

ชุด validation ใช้แม่แบบเดิมกับเลขชุดอื่น ส่วน final ใช้หกหัวข้อและแม่แบบที่แยกจากชุดฝึกและ validation การตรวจซ้ำหลังแทนตัวเลขไม่รับประกันว่าโจทย์ทุกคู่ต่างกันด้านความหมาย เก็บ validation, final, ผลประเมิน และข้อมูลผู้เรียนออกจากการฝึกเสมอ

## ก่อนทดสอบรุ่นที่ฝึกเสร็จ

1. ตรวจ [ผลการฝึกที่บันทึกไว้](evidence/gemma-result.json) งานนี้ใช้ LoRA rank 8 กับ `q_proj,v_proj` เป็นเวลา 1 epoch ที่ learning rate 0.0001 แยก [Training Winrates](https://docs.adaptionlabs.ai/autoscientist/interpreting-results) ของแพลตฟอร์มออกจากผลสอบ Filo เสมอ
2. ยืนยันว่า Adaption ให้เรียกทั้ง Base และ checkpoint ที่ฝึกจาก parent เดียวกันได้จริง ตรวจชื่อรุ่นและรุ่นที่ให้บริการจากหลักฐานของผู้ให้บริการ อย่าใช้ run ID หรือ [ไฟล์ checkpoint](https://docs.adaptionlabs.ai/autoscientist/download-the-model/) แทน inference ID หากยังยืนยันไม่ได้ให้หยุดที่รายงานสถานะและผลจากแพลตฟอร์ม
3. เมื่อยืนยันได้แล้ว ให้ใช้ [แผนประเมินแบบจับคู่](README.md#gemma-evaluation-gate) ผ่าน direct Adaption ทั้งสองรุ่น กำหนด `--parent-model` ให้ตรงกับ `ADAPTION_BASE_MODEL` ที่ตรวจสอบแล้ว ชุด validation ครบ 80 กลุ่มใช้ 480 คำขอ ส่วน final ครบ 24 กลุ่มใช้ 144 คำขอ คำสั่ง `--dry-run` ตรวจแผนโดยไม่เรียกโมเดล

### เกณฑ์ตัดสินที่กำหนดไว้ก่อนเห็นคะแนน

- เลือก checkpoint ด้วย validation เท่านั้น ต้องผ่านครบสามเงื่อนไขมากกว่า Base โดยไม่เพิ่ม false abstention, invalid JSON หรือคำตอบเมื่อขาดกฎ ตรวจ regression ค่าเฉลี่ยและ Merge ภาษาไทยแยก ถ้าไม่ผ่านให้เก็บผลและคงระบบเดิม
- หลังล็อกการตั้งค่า ประเมิน final ทั้ง 24 กลุ่มแบบจับคู่ รายงานทั้งชนะ เสีย และเสมอ แยก valid, counterfactual, missing, false stops, invalid และ citation errors ตรวจ trace ผิดเลขหรืออ้างกฎผิดแม้ ID ถูกด้วยมือ รวมกรณี invalid ที่อาจมีคำตอบหลุด ถ้าขาดกฎต้องได้ STUCK 24/24 จึงจะผ่านเกณฑ์ด้านนี้ ผลขนาดเล็กเป็นหลักฐานเฉพาะชุดทดสอบ
- การฝึกเสร็จไม่สลับโมเดลบนเว็บโดยอัตโนมัติ คง hosted Gemma และ Prompt A สำหรับเดโมจนกว่าจะยืนยัน endpoint ผ่านเกณฑ์ด้านบน และตรวจ schema กับ flow จริงครบก่อน freeze 27 ธ.ค. 2026 เวลา 15:30 ICT

## ผลและตัวเลือกเดิม ณ 24 ธ.ค. 2026

ผู้ใช้เลือก **DeepSeek V4.1 Flash** สำหรับการทดสอบ hosted validation แยกจากงานฝึก Gemma รายการด้านล่างสะท้อนสิทธิ์บัญชีในวันนั้น

### รุ่นที่ทดสอบผ่าน Adaption ได้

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

### โมเดลฝึกใน AutoScientist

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

ชุดฝึก 2,160 แถวเดิมต่ำกว่า [จำนวนขั้นต่ำ](https://docs.adaptionlabs.ai/autoscientist/supported-models/) 10,000 แถวของ Gemma 4 31B text จึงเพิ่มเฉพาะข้อมูลฝึกเป็น 10,800 แถว

### ตรวจผล DeepSeek รอบ 24 ธ.ค. ย้อนหลัง

[บันทึก DeepSeek V4.1 Flash](evidence/deepseek-v41-findings.md) สรุปข้อมูล ณ 24 ธ.ค. ก่อนทดสอบ Base Gemma และฝึก LoRA ในวันที่ 27 ธ.ค.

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
