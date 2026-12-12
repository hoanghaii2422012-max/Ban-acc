import asyncio, os, logging, aiosqlite, urllib.parse
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder as IKB
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

load_dotenv()
BOT = Bot(token=os.getenv("BOT_TOKEN"))
ADMINS = [int(x.strip()) for x in os.getenv("ADMIN_IDS").split(",") if x.strip()]
ADMIN_U = os.getenv("ADMIN_USERNAME")
BANK_ID, BANK_ACC, BANK_OWNER = os.getenv("BANK_ID"), os.getenv("BANK_ACC"), os.getenv("BANK_OWNER")
REF_BONUS = 1
DB, dp = "data/shop.db", Dispatcher(storage=MemoryStorage())
logging.basicConfig(level=logging.INFO)
def adm(uid): return uid in ADMINS

async def notify_admin(text, kb=None):
    for a in ADMINS:
        try: await BOT.send_message(a, text, parse_mode="HTML", reply_markup=kb)
        except: pass

async def q(sql, p=()):
    async with aiosqlite.connect(DB) as d: await d.execute(sql, p); await d.commit()
async def one(sql, p=()):
    async with aiosqlite.connect(DB) as d: return await (await d.execute(sql, p)).fetchone()
async def many(sql, p=()):
    async with aiosqlite.connect(DB) as d: return await (await d.execute(sql, p)).fetchall()

async def init():
    os.makedirs("data", exist_ok=True)
    async with aiosqlite.connect(DB) as d:
        await d.executescript("""
        CREATE TABLE IF NOT EXISTS a (id INTEGER PRIMARY KEY AUTOINCREMENT, name, price, data, photo, sold INTEGER DEFAULT 0, sold_to);
        CREATE TABLE IF NOT EXISTS u (id INTEGER PRIMARY KEY, uname, fname, bal INTEGER DEFAULT 0, ref_by INTEGER DEFAULT 0, total_dep INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS dep (id INTEGER PRIMARY KEY AUTOINCREMENT, uid, amt, content, ts TEXT DEFAULT CURRENT_TIMESTAMP, status TEXT DEFAULT 'PENDING');
        CREATE TABLE IF NOT EXISTS o (id INTEGER PRIMARY KEY AUTOINCREMENT, uid, aid, price, ts TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS c (code TEXT PRIMARY KEY, dtype, dval, mx INTEGER DEFAULT 0, used INTEGER DEFAULT 0, act INTEGER DEFAULT 1);
        """); await d.commit()

class S(StatesGroup): 
    an, ap, ad, aph, ep, bf, cc, ct, cv, cm, ac, bc, dep_amt = [State() for _ in range(13)]

CHATTING_USERS, ADMIN_REPLY_TO = set(), {}

def M(admin=False):
    k = IKB()
    k.button(text="🛒 Cửa Hàng ACC", callback_data="shop")
    k.button(text="💰 Nạp Tiền", callback_data="dep")
    k.button(text="👤 Tài Khoản", callback_data="bal")
    k.button(text="🏆 BXH Nạp", callback_data="top")
    k.button(text="🎁 Giới Thiệu", callback_data="ref")
    k.button(text="📜 Lịch Sử Mua", callback_data="hist")
    if admin: k.button(text="⚙️ Quản Trị (Admin)", callback_data="adm"); k.adjust(1, 2, 2, 1, 1)
    else: k.adjust(1, 2, 2, 1)
    return k.as_markup()

def AM():
    k = IKB()
    for t, d in [("➕ Thêm ACC", "a_add"), ("📁 Nhập từ file", "a_bulk"), ("📊 Kho ACC", "a_list"), ("🎟 Mã Giảm Giá", "a_coup"), ("📢 Thông Báo", "a_bc"), ("💰 LS Nạp", "a_dep"), ("🧾 LS Bán", "a_ord"), ("🔙 Về Menu", "back")]: k.button(text=t, callback_data=d)
    k.adjust(1, 1, 1, 1, 1, 2, 1); return k.as_markup()

@dp.message(Command("start"))
async def start(m: types.Message):
    args = m.text.split()
    ref_id = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
    if ref_id == m.from_user.id: ref_id = 0
    user = await one("SELECT 1 FROM u WHERE id=?", (m.from_user.id,))
    if not user: 
        await q("INSERT INTO u (id, uname, fname, ref_by) VALUES (?,?,?,?)", (m.from_user.id, m.from_user.username or "", m.from_user.full_name, ref_id))
        if ref_id > 0:
            try: await BOT.send_message(ref_id, f"🎉 <b>CÓ NGƯỜI MỚI THAM GIA</b>\n👤 <b>{m.from_user.full_name}</b> đã tham gia qua link của bạn!", parse_mode="HTML")
            except: pass
    await m.answer(f"✨ <b>CHÀO MỪNG {m.from_user.full_name.upper()}</b> ✨\n━━━━━━━━━━━━━━━━━━\n🤖 Bot bán ACC tự động 24/7.\n💎 Giao dịch nhanh chóng, bảo mật.\n\n👇 <i>Chọn chức năng:</i>", parse_mode="HTML", reply_markup=M(adm(m.from_user.id)))

@dp.callback_query(F.data == "back")
async def back(cb): await cb.message.edit_text("🏠 <b>MENU CHÍNH</b>\n👇 Chọn chức năng:", parse_mode="HTML", reply_markup=M(adm(cb.from_user.id)))

@dp.callback_query(F.data == "top")
async def show_top(cb):
    rows = await many("SELECT fname, total_dep FROM u ORDER BY total_dep DESC LIMIT 10")
    text = "🏆 <b>BẢNG XẾP HẠNG NẠP</b> 🏆\n━━━━━━━━━━━━━━━━━━\n"
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    has_data = False
    for idx, (name, total) in enumerate(rows):
        if total > 0: has_data = True; text += f"{medals[idx]} <b>{name}</b> - {total:,}đ\n"
    if not has_data: text += "<i>Chưa có ai nạp tiền.</i>"
    k = IKB(); k.button(text="🔙 Quay Lại", callback_data="back")
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data == "ref")
async def show_ref(cb):
    bot_info = await BOT.get_me()
    link = f"https://t.me/{bot_info.username}?start={cb.from_user.id}"
    r = await one("SELECT COUNT(*) FROM u WHERE ref_by=?", (cb.from_user.id,)); count = r[0] if r else 0
    text = (f"🎁 <b>CHƯƠNG TRÌNH GIỚI THIỆU</b>\n━━━━━━━━━━━━━━━━━━\nNhận ngay <b>{REF_BONUS}%</b> hoa hồng khi người được giới thiệu nạp tiền!\n\n🔗 <b>Link của bạn:</b>\n<code>{link}</code>\n\n👥 Đã giới thiệu: <b>{count}</b> người.")
    k = IKB(); k.button(text="🔙 Quay Lại", callback_data="back")
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data == "bal")
async def bal(cb):
    r = await one("SELECT bal FROM u WHERE id=?", (cb.from_user.id,)); k = IKB(); k.button(text="💰 Nạp Thêm", callback_data="dep"); k.button(text="🔙 Quay Lại", callback_data="back"); k.adjust(1)
    await cb.message.edit_text(f"👤 <b>TÀI KHOẢN</b>\n━━━━━━━━━━━━━━━━━━\n🆔 ID: <code>{cb.from_user.id}</code>\n💵 Số dư: <b>{(r[0] if r else 0):,}đ</b>", parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data == "dep")
async def dep_start(cb: CallbackQuery, state: FSMContext): 
    await state.set_state(S.dep_amt); await cb.message.edit_text("💰 <b>NẠP TIỀN</b>\n━━━━━━━━━━━━━━━━━━\n👉 Nhập <b>số tiền</b> muốn nạp:\n📌 <i>Ví dụ: 10000, 50000...</i>", parse_mode="HTML")

@dp.message(S.dep_amt)
async def dep_gen(m: types.Message, state: FSMContext):
    if not m.text.isdigit() or int(m.text) < 1000: 
        return await m.answer("❌ Vui lòng nhập số tiền hợp lệ (tối thiểu 1,000đ).")
    amt, _ = int(m.text), await state.clear()
    content = f"TRANO99 {m.from_user.id}"
    qr = f"https://qr.sepay.vn/img?acc={BANK_ACC}&bank={BANK_ID}&amount={amt}&des={urllib.parse.quote(content)}"
    await q("INSERT INTO dep (uid, amt, content) VALUES (?,?,?)", (m.from_user.id, amt, content))
    dep_id = (await one("SELECT last_insert_rowid()"))[0]
    cap = (
        f"🧾 <b>HÓA ĐƠN THANH TOÁN</b> 🧾\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"👤 Khách: <b>{m.from_user.full_name}</b>\n"
        f"💵 Số tiền: <b>{amt:,}đ</b>\n"
        f"🏦 Bank: <b>{BANK_ID}</b>\n"
        f"💳 STK: <code>{BANK_ACC}</code>\n"
        f"👤 Chủ TK: <b>{BANK_OWNER}</b>\n"
        f"📝 ND CK: <code>{content}</code>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"👉 Quét mã QR để CK.\n"
        f"⚠️ Chuyển xong bấm nút bên dưới."
    )
    k = IKB()
    k.button(text="✅ Tôi Đã Chuyển Khoản", callback_data=f"dep_cf_{dep_id}")
    k.button(text="💬 Nhắn Admin", url=f"https://t.me/{ADMIN_U}")
    k.button(text="🔙 Hủy", callback_data="back")
    k.adjust(1)
    try: 
        await m.answer_photo(qr, caption=cap, parse_mode="HTML", reply_markup=k.as_markup())
    except: 
        await m.answer("❌ Lỗi tạo QR. LH Admin.")
@dp.callback_query(F.data.startswith("dep_cf_"))
async def dep_cf(cb: CallbackQuery):
    dep_id = int(cb.data.split("_")[2]); r = await one("SELECT uid, amt, content FROM dep WHERE id=?", (dep_id,))
    if not r: return await cb.answer("❌ Không tìm thấy hóa đơn!", show_alert=True)
    uid, amt, content = r[0], r[1], r[2]
    k = IKB(); k.button(text="✅ DUYỆT (CỘNG TIỀN)", callback_data=f"dep_ok_{dep_id}"); k.button(text="❌ TỪ CHỐI", callback_data=f"dep_no_{dep_id}"); k.adjust(1)
    await notify_admin(f"🔔 <b>YÊU CẦU NẠP TIỀN</b>\n━━━━━━━━━━━━━━━━━━\n👤 Khách: {cb.from_user.full_name}\n🆔 ID: <code>{uid}</code>\n💵 Tiền: <b>{amt:,}đ</b>\n📝 ND: <code>{content}</code>", k.as_markup())
    try:
        if cb.message.caption: await cb.message.edit_caption(caption=cb.message.caption + "\n\n⏳ <i>Đã gửi Admin. Chờ duyệt...</i>", parse_mode="HTML", reply_markup=None)
        else: await cb.message.edit_text("⏳ <i>Đã gửi Admin. Chờ duyệt...</i>", parse_mode="HTML")
    except: pass
    await cb.answer("Đã gửi Admin!")

@dp.callback_query(F.data.startswith("dep_ok_"))
async def dep_ok(cb: CallbackQuery):
    if not adm(cb.from_user.id): return await cb.answer("Chỉ Admin mới có quyền duyệt!", show_alert=True)
    dep_id = int(cb.data.split("_")[2]); r = await one("SELECT uid, amt, status FROM dep WHERE id=?", (dep_id,))
    if not r or r[2] == 'DONE': return await cb.answer("Đã duyệt rồi!", show_alert=True)
    uid, amt = r[0], r[1]
    await q("UPDATE u SET bal=bal+?, total_dep=total_dep+? WHERE id=?", (amt, amt, uid)); await q("UPDATE dep SET status='DONE' WHERE id=?", (dep_id,))
    ref_row = await one("SELECT ref_by FROM u WHERE id=?", (uid,))
    if ref_row and ref_row[0] > 0:
        bonus = int(amt * REF_BONUS / 100); await q("UPDATE u SET bal=bal+? WHERE id=?", (bonus, ref_row[0]))
        try: await BOT.send_message(ref_row[0], f"🎁 <b>HOA HỒNG GIỚI THIỆU</b>\nBạn nhận được <b>+{bonus:,}đ</b> từ người bạn giới thiệu nạp tiền!", parse_mode="HTML")
        except: pass
    try: await BOT.send_message(uid, f"✅ <b>NẠP TIỀN THÀNH CÔNG</b>\n💵 +<b>{amt:,}đ</b>", parse_mode="HTML")
    except: pass
    await cb.message.edit_text(f"✅ Đã duyệt <b>+{amt:,}đ</b> cho <code>{uid}</code>.", parse_mode="HTML")

@dp.callback_query(F.data.startswith("dep_no_"))
async def dep_no(cb: CallbackQuery):
    if not adm(cb.from_user.id): return await cb.answer("Chỉ Admin mới có quyền duyệt!", show_alert=True)
    dep_id = int(cb.data.split("_")[2]); r = await one("SELECT uid, amt FROM dep WHERE id=?", (dep_id,))
    if not r: return await cb.answer("Lỗi!", show_alert=True)
    uid, amt = r; await q("UPDATE dep SET status='FAIL' WHERE id=?", (dep_id,))
    try: await BOT.send_message(uid, f"❌ <b>NẠP TIỀN BỊ TỪ CHỐI</b>\nLH Admin: <b>@{ADMIN_U}</b>", parse_mode="HTML")
    except: pass
    await cb.message.edit_text(f"❌ Đã từ chối đơn của <code>{uid}</code>.", parse_mode="HTM")
@dp.callback_query(F.data == "chat_admin")
async def start_chat_admin(cb: CallbackQuery):
    CHATTING_USERS.add(cb.from_user.id)
    await cb.message.answer("💬 ĐÃ KẾT NỐI VỚI ADMIN\n\nBây giờ bạn hãy nhắn tin trực tiếp ở đây:\n• Số tiền đã chuyển\n• Nội dung chuyển khoản\n\nTin nhắn sẽ được gửi ngay tới Admin.\nGõ /huy để thoát.", parse_mode="Markdown")
    await cb.answer()

@dp.callback_query(F.data.startswith("reply_"))
async def admin_click_reply(cb: CallbackQuery):
    if not adm(cb.from_user.id): return await cb.answer("Không có quyền!", show_alert=True)
    target_uid = int(cb.data.split("_")[1])
    ADMIN_REPLY_TO[cb.from_user.id] = target_uid
    await cb.message.answer(f"✍️ Nhập nội dung trả lời cho khách (ID: `{target_uid}`):\n(Gõ /huy để hủy)", parse_mode="Markdown")

@dp.message(Command("huy"))
async def cancel_chat(m: types.Message, state: FSMContext):
    CHATTING_USERS.discard(m.from_user.id)
    if m.from_user.id in ADMIN_REPLY_TO: del ADMIN_REPLY_TO[m.from_user.id]
    await state.clear(); await m.answer("❌ Đã thoát chế độ chat.", reply_markup=M(adm(m.from_user.id)))

@dp.message(F.text & ~F.text.startswith("/"))
@dp.message(F.photo)
async def relay_messages(msg: types.Message, state: FSMContext):
    if not msg.text and not msg.photo: return
    if adm(msg.from_user.id) and msg.from_user.id in ADMIN_REPLY_TO:
        target = ADMIN_REPLY_TO[msg.from_user.id]
        try:
            await BOT.send_message(target, f"💬 Admin trả lời:\n{msg.text or '[Hình ảnh]'}", parse_mode="Markdown")
            if msg.photo: await BOT.send_photo(target, msg.photo[-1].file_id)
            await msg.answer(f"✅ Đã gửi tới khách {target}.")
        except: await msg.answer(f"❌ Lỗi: Khách đã chặn bot.")
        del ADMIN_REPLY_TO[msg.from_user.id]; return
    if msg.from_user.id in CHATTING_USERS:
        k = IKB(); k.button(text="↩️ Trả lời", callback_data=f"reply_{msg.from_user.id}"); k.adjust(1)
        for a in ADMINS:
            try:
                await BOT.send_message(a, f"📩 Tin nhắn từ khách:\n👤 {msg.from_user.full_name} ({msg.from_user.id})\n─────────────", parse_mode="Markdown", reply_markup=k.as_markup())
                await BOT.copy_message(chat_id=a, from_chat_id=msg.chat.id, message_id=msg.message_id)
            except: pass
@dp.callback_query(F.data == "shop")
async def shop(cb):
    accs = await many("SELECT id, name, price FROM a WHERE sold=0 ORDER BY id")
    if not accs: return await cb.message.edit_text("😔 <b>Kho đã hết ACC.</b>", parse_mode="HTML", reply_markup=M(adm(cb.from_user.id)))
    t, k = "🛒 <b>CỬA HÀNG ACC</b>\n━━━━━━━━━━━━━━━━━━\n", IKB()
    for i, n, p in accs: t += f"🔹 <code>#{i}</code> | {n} - <b>{p:,}đ</b>\n"; k.button(text=f"🛍 {n} ({p:,}đ)", callback_data=f"v_{i}")
    k.button(text="🔙 Quay Lại", callback_data="back"); k.adjust(1); await cb.message.edit_text(t + "\n👇 <i>Chọn ACC:</i>", parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data.startswith("v_"))
async def view(cb):
    r = await one("SELECT * FROM a WHERE id=? AND sold=0", (int(cb.data[2:]),))
    if not r: return await cb.answer("Đã bán!", show_alert=True)
    _, n, p, _, ph, *_ = r; cap = f"📦 <b>CHI TIẾT ACC</b>\n━━━━━━━━━━━━━━━━━━\n🏷 Tên: <b>{n}</b>\n💵 Giá: <b>{p:,}đ</b>\n━━━━━━━━━━━━━━━━━━\n💳 <i>Có thể áp dụng mã giảm giá.</i>"
    k = IKB(); k.button(text="💳 Mua Ngay", callback_data=f"b_{r[0]}"); k.button(text="🎟 Nhập Mã Giảm Giá", callback_data=f"cp_{r[0]}"); k.button(text="🔙 Quay Lại", callback_data="shop"); k.adjust(1)
    if ph: await cb.bot.send_photo(cb.from_user.id, ph, caption=cap, parse_mode="HTML", reply_markup=k.as_markup()); await cb.message.delete()
    else: await cb.message.edit_text(cap, parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data.startswith("b_"))
async def buy(cb):
    aid = int(cb.data[2:]); r = await one("SELECT * FROM a WHERE id=? AND sold=0", (aid,))
    if not r: return await cb.answer("Đã bán!", show_alert=True)
    _, n, p, data, *_ = r; u = await one("SELECT bal FROM u WHERE id=?", (cb.from_user.id,))
    if (u[0] if u else 0) < p: return await cb.answer(f"❌ Cần {p:,}đ. Nạp thêm!", show_alert=True)
    await q("UPDATE u SET bal=bal-? WHERE id=?", (p, cb.from_user.id)); await q("UPDATE a SET sold=1, sold_to=? WHERE id=?", (cb.from_user.id, aid)); await q("INSERT INTO o (uid, aid, price) VALUES (?,?,?)", (cb.from_user.id, aid, p))
    await cb.bot.send_message(cb.from_user.id, f"✅ <b>MUA THÀNH CÔNG</b>\n📦 {n}\n💵 Đã trả: <b>{p:,}đ</b>\n🔑 <b>ACC:</b>\n<code>{data}</code>\n\n⚠️ <i>Đổi pass ngay!</i>", parse_mode="HTML")
    await notify_admin(f"🔔 {cb.from_user.full_name} mua #{aid} - {p:,}đ"); await cb.message.edit_text("🎉 <b>Thành công!</b>"); await cb.answer("OK")

@dp.callback_query(F.data.startswith("cp_"))
async def cp(cb, state: FSMContext): await state.update_data(aid=int(cb.data[3:])); await state.set_state(S.ac); await cb.message.answer("🎟 Nhập <b>mã giảm giá</b>:\n<i>(Gõ /huy để hủy)</i>", parse_mode="HTML")

@dp.message(S.ac)
async def cp_apply(m: types.Message, state: FSMContext):
    d = await state.get_data(); aid = d["aid"]; await state.clear()
    code = m.text.strip().upper(); c = await one("SELECT * FROM c WHERE code=?", (code,))
    if not c or not c[5] or (c[3] > 0 and c[4] >= c[3]): return await m.answer("❌ Mã không hợp lệ hoặc hết lượt.")
    acc = await one("SELECT price FROM a WHERE id=? AND sold=0", (aid,))
    if not acc: return await m.answer("❌ ACC đã bán!")
    p = acc[0]; disc = int(p * c[2] / 100) if c[1] == "percent" else min(c[2], p); f = p - disc
    k = IKB(); k.button(text=f"✅ Thanh Toán {f:,}đ", callback_data=f"bc_{aid}_{code}"); k.button(text="🔙 Hủy", callback_data=f"v_{aid}"); k.adjust(1)
    await m.answer(f"🎟 <b>ÁP MÃ THÀNH CÔNG</b>\nMã: <code>{code}</code>\nGiá gốc: {p:,}đ\nGiảm: <b>-{disc:,}đ</b>\nThanh toán: <b>{f:,}đ</b>", parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data.startswith("bc_"))
async def bc(cb):
    _, aid, code = cb.data.split("_", 2); aid = int(aid); r = await one("SELECT * FROM a WHERE id=? AND sold=0", (aid,))
    if not r: return await cb.answer("Đã bán!", show_alert=True)
    _, n, p, data, *_ = r; c = await one("SELECT * FROM c WHERE code=?", (code,))
    if not c or not c[5] or (c[3] > 0 and c[4] >= c[3]): return await cb.answer("Mã lỗi!", show_alert=True)
    disc = int(p * c[2] / 100) if c[1] == "percent" else min(c[2], p); f = p - disc; u = await one("SELECT bal FROM u WHERE id=?", (cb.from_user.id,))
    if (u[0] if u else 0) < f: return await cb.answer("❌ Không đủ tiền!", show_alert=True)
    await q("UPDATE u SET bal=bal-? WHERE id=?", (f, cb.from_user.id)); await q("UPDATE a SET sold=1, sold_to=? WHERE id=?", (cb.from_user.id, aid)); await q("INSERT INTO o (uid, aid, price) VALUES (?,?,?)", (cb.from_user.id, aid, f)); await q("UPDATE c SET used=used+1 WHERE code=?", (code,))
    await cb.bot.send_message(cb.from_user.id, f"✅ <b>MUA THÀNH CÔNG</b>\n📦 {n}\n💵 Đã trả: <b>{f:,}đ</b> (Giảm {disc:,}đ)\n🔑 <b>ACC:</b>\n<code>{data}</code>", parse_mode="HTML")
    await notify_admin(f"🔔 {cb.from_user.full_name} mua #{aid} (Mã: {code}) - Thu: {f:,}đ"); await cb.message.edit_text("🎉 <b>Thành công!</b>"); await cb.answer("OK")

@dp.callback_query(F.data == "hist")
async def hist(cb):
    rows = await many("SELECT a.name, o.price, o.ts FROM o JOIN a ON a.id=o.aid WHERE o.uid=? ORDER BY o.id DESC LIMIT 20", (cb.from_user.id,))
    if not rows: return await cb.answer("Chưa mua ACC nào!", show_alert=True)
    t = "📜 <b>LỊCH SỬ MUA</b>\n━━━━━━━━━━━━━━━━━━\n" + "".join(f"🔹 {n} - <b>{p:,}đ</b> <i>({d})</i>\n" for n, p, d in rows)
    k = IKB(); k.button(text="🔙 Quay Lại", callback_data="back"); await cb.message.edit_text(t, parse_mode="HTML", reply_markup=k.as_markup())

@dp.callback_query(F.data == "adm")
async def admin(cb):
    if not adm(cb.from_user.id): return await cb.answer("Bạn không có quyền truy cập!", show_alert=True)
    await cb.message.edit_text(f"⚙️ <b>QUẢN TRỊ VIÊN</b>\n━━━━━━━━━━━━━━━━━━\n👋 Chào <b>{cb.from_user.full_name}</b>.\n👇 Chọn thao tác:", parse_mode="HTML", reply_markup=AM())

@dp.callback_query(F.data == "a_add")
async def a_add(cb, state: FSMContext): await state.set_state(S.an); await cb.message.edit_text("1️⃣ Nhập <b>Tên ACC</b>:", parse_mode="HTML")
@dp.message(S.an)
async def an(m, state): await state.update_data(n=m.text); await state.set_state(S.ap); await m.answer("2️⃣ Nhập <b>Giá</b> (số):", parse_mode="HTML")
@dp.message(S.ap)
async def ap(m, state):
    if not m.text.isdigit(): return await m.answer("❌ Số thôi:")
    await state.update_data(p=int(m.text)); await state.set_state(S.ad); await m.answer("3️⃣ Nhập <b>Data ACC</b> (user|pass):", parse_mode="HTML")
@dp.message(S.ad)
async def ad(m, state): await state.update_data(d=m.text); await state.set_state(S.aph); await m.answer("4️⃣ Gửi <b>Ảnh demo</b> hoặc gõ `skip`:", parse_mode="HTML")
@dp.message(S.aph, F.photo | F.text)
async def aph(m, state):
    d = await state.get_data()
    if "aid" in d:
        if not m.photo: return await m.answer("❌ Gửi ảnh:")
        await q("UPDATE a SET photo=? WHERE id=?", (m.photo[-1].file_id, d["aid"])); await state.clear(); return await m.answer("✅ Đã đổi ảnh.", reply_markup=AM())
    pid = m.photo[-1].file_id if m.photo else None
    if not pid and (not m.text or m.text.lower() != "skip"): return await m.answer("❌ Gửi ảnh hoặc `skip`:")
    await q("INSERT INTO a (name, price, data, photo) VALUES (?,?,?,?)", (d["n"], d["p"], d["d"], pid)); await state.clear(); await m.answer(f"✅ Đã thêm <b>{d['n']}</b>.", parse_mode="HTML", reply_markup=AM())
@dp.callback_query(F.data == "a_bulk")
async def a_bulk(cb, state: FSMContext): await state.set_state(S.bf); await cb.message.edit_text("📁 Gửi file <b>.txt</b> (Mỗi dòng: <code>Tên | Giá | Data</code>):", parse_mode="HTML")
@dp.message(S.bf, F.document)
async def bf(m, state):
    if not m.document.file_name.lower().endswith(".txt"): return await m.answer("❌ .txt thôi.")
    f = await m.bot.get_file(m.document.file_id); path = f"data/{m.document.file_name}"; await m.bot.download_file(f.file_path, path)
    items = [(p[0], int(p[1]), "|".join(p[2:])) for l in open(path, encoding="utf-8") if len(p:=[x.strip() for x in l.strip().split("|")])>=3 and p[1].isdigit()]; os.remove(path)
    if not items: return await m.answer("❌ File lỗi.")
    async with aiosqlite.connect(DB) as db: await db.executemany("INSERT INTO a (name, price, data) VALUES (?,?,?)", items); await db.commit()
    await state.clear(); await m.answer(f"✅ Nhập <b>{len(items)}</b> ACC.", parse_mode="HTML", reply_markup=AM())
@dp.callback_query(F.data == "a_list")
async def a_list(cb):
    if not adm(cb.from_user.id): return
    accs = await many("SELECT id, name, price, sold FROM a ORDER BY id"); t, k = "📊 <b>KHO ACC</b>\n━━━━━━━━━━━━━━━━━━\n", IKB()
    if not accs: t += "<i>Trống.</i>"
    for i, n, p, s in accs: t += f"<code>#{i}</code> {n} - {p:,}đ ({'✅' if s else '🟢'})\n"; k.button(text=f"✏️ Sửa #{i}", callback_data=f"e_{i}"); k.button(text=f"🗑 Xóa #{i}", callback_data=f"dl_{i}")
    k.button(text="🔙 Quay Lại", callback_data="adm"); k.adjust(2); await cb.message.edit_text(t, parse_mode="HTML", reply_markup=k.as_markup())
@dp.callback_query(F.data.startswith("e_"))
async def edit(cb):
    if not adm(cb.from_user.id): return
    i = int(cb.data[2:]); k = IKB(); k.button(text="💵 Đổi Giá", callback_data=f"pp_{i}"); k.button(text="🖼 Đổi Ảnh", callback_data=f"ph_{i}"); k.button(text="🔙", callback_data="a_list"); k.adjust(1); await cb.message.edit_text(f"Sửa ACC <b>#{i}</b>:", parse_mode="HTML", reply_markup=k.as_markup())
@dp.callback_query(F.data.startswith("pp_"))
async def pp(cb, state: FSMContext): await state.update_data(aid=int(cb.data[3:])); await state.set_state(S.ep); await cb.message.edit_text("Nhập <b>Giá mới</b>:", parse_mode="HTML")
@dp.message(S.ep)
async def ep(m, state):
    if not m.text.isdigit(): return await m.answer("❌ Số:")
    d = await state.get_data(); await q("UPDATE a SET price=? WHERE id=?", (int(m.text), d["aid"])); await state.clear(); await m.answer("✅ Đã đổi giá.", reply_markup=AM())
@dp.callback_query(F.data.startswith("ph_"))
async def ph(cb, state: FSMContext): await state.update_data(aid=int(cb.data[3:])); await state.set_state(S.aph); await cb.message.edit_text("Gửi ảnh mới:")
@dp.callback_query(F.data.startswith("dl_"))
async def dl(cb):
    if not adm(cb.from_user.id): return
    await q("DELETE FROM a WHERE id=?", (int(cb.data[3:]),)); await cb.answer("Đã xóa", show_alert=True); await a_list(cb)
@dp.callback_query(F.data == "a_coup")
async def a_coup(cb):
    if not adm(cb.from_user.id): return
    rows = await many("SELECT code, dtype, dval, mx, used, act FROM c ORDER BY code"); t, k = "🎟 <b>MÃ GIẢM GIÁ</b>\n━━━━━━━━━━━━━━━━━━\n", IKB()
    if not rows: t += "<i>Chưa có mã.</i>\n"
    for c, dt, v, m, u, a in rows: t += f"{'🟢' if a else '🔴'} <code>{c}</code> - {(f'{v}%' if dt=='percent' else f'{v:,}đ')} (Dùng: {u}/{m if m else '∞'})\n"; k.button(text=f"{'🔴 Tắt' if a else '🟢 Bật'} {c}", callback_data=f"tg_{c}"); k.button(text=f"🗑 Xóa {c}", callback_data=f"cd_{c}")
    k.button(text="➕ Tạo Mã", callback_data="cadd"); k.button(text="🔙", callback_data="adm"); k.adjust(2, 1, 1); await cb.message.edit_text(t, parse_mode="HTML", reply_markup=k.as_markup())
@dp.callback_query(F.data == "cadd")
async def cadd(cb, state: FSMContext): await state.set_state(S.cc); await cb.message.edit_text("1️⃣ Nhập <b>Mã GG</b>:")
@dp.message(S.cc)
async def cc(m, state):
    code = m.text.strip().upper()
    if not code or " " in code: return await m.answer("❌ Không dấu cách:")
    if await one("SELECT 1 FROM c WHERE code=?", (code,)): return await m.answer("❌ Mã tồn tại:")
    await state.update_data(code=code); await state.set_state(S.ct); k = IKB(); k.button(text="%", callback_data="ct_percent"); k.button(text="VNĐ", callback_data="ct_fixed"); k.adjust(2); await m.answer("2️⃣ Loại giảm:", reply_markup=k.as_markup())
@dp.callback_query(F.data.startswith("ct_"))
async def ct(cb, state: FSMContext): await state.update_data(dtype=cb.data[3:]); await state.set_state(S.cv); await cb.message.edit_text("3️⃣ Nhập <b>Giá trị</b>:")
@dp.message(S.cv)
async def cv(m, state):
    if not m.text.isdigit(): return await m.answer("❌ Số:")
    await state.update_data(dval=int(m.text)); await state.set_state(S.cm); await m.answer("4️⃣ Max lượt dùng (0=∞):")
@dp.message(S.cm)
async def cm(m, state):
    if not m.text.isdigit(): return await m.answer("❌ Số:")
    d = await state.get_data(); await q("INSERT INTO c (code, dtype, dval, mx) VALUES (?,?,?,?)", (d["code"], d["dtype"], d["dval"], int(m.text))); await state.clear(); await m.answer(f"✅ Đã tạo mã <code>{d['code']}</code>.", parse_mode="HTML", reply_markup=AM())
@dp.callback_query(F.data.startswith("tg_"))
async def tg(cb):
    if not adm(cb.from_user.id): return
    c = cb.data[3:]; r = await one("SELECT act FROM c WHERE code=?", (c,))
    if r: await q("UPDATE c SET act=? WHERE code=?", (0 if r[0] else 1, c))
    await a_coup(cb)
@dp.callback_query(F.data.startswith("cd_"))
async def cd(cb):
    if not adm(cb.from_user.id): return
    await q("DELETE FROM c WHERE code=?", (cb.data[3:],)); await a_coup(cb)
@dp.callback_query(F.data == "a_bc")
async def a_bc(cb, state: FSMContext):
    if not adm(cb.from_user.id): return
    users = await many("SELECT id FROM u"); await state.set_state(S.bc); await cb.message.edit_text(f"📢 <b>THÔNG BÁO</b>\nSẽ gửi tới <b>{len(users)}</b> người.\n👇 Nhập nội dung:", parse_mode="HTML")
@dp.message(S.bc)
async def bc_send(m, state):
    if not adm(m.from_user.id): return
    await state.clear(); users = await many("SELECT id FROM u"); await m.answer(f"📤 Đang gửi {len(users)}..."); ok = fail = 0
    for (uid,) in users:
        try: await m.copy_to(uid); ok += 1
        except: fail += 1
        await asyncio.sleep(0.05)
    await m.answer(f"✅ <b>Xong!</b> OK: {ok} | Lỗi: {fail}", parse_mode="HTML")
@dp.callback_query(F.data == "a_dep")
async def a_dep(cb):
    if not adm(cb.from_user.id): return
    rows = await many("SELECT uid, amt, status, ts FROM dep ORDER BY id DESC LIMIT 20")
    t = "💰 <b>LỊCH SỬ NẠP</b>\n━━━━━━━━━━━━━━━━━━\n" + "".join(f"{'✅' if s=='DONE' else ('❌' if s=='FAIL' else '⏳')} <code>{u}</code> - <b>{a:,}đ</b> <i>({d})</i>\n" for u, a, s, d in rows)
    k = IKB(); k.button(text="🔙", callback_data="adm"); await cb.message.edit_text(t or "Trống", parse_mode="HTML", reply_markup=k.as_markup())
@dp.callback_query(F.data == "a_ord")
async def a_ord(cb):
    if not adm(cb.from_user.id): return
    rows = await many("SELECT o.uid, a.name, o.price, o.ts FROM o JOIN a ON a.id=o.aid ORDER BY o.id DESC LIMIT 20")
    t = "🧾 <b>LỊCH SỬ BÁN</b>\n━━━━━━━━━━━━━━━━━━\n" + "".join(f"✅ <code>{u}</code> mua <b>{n}</b> - {p:,}đ <i>({d})</i>\n" for u, n, p, d in rows)
    k = IKB(); k.button(text="🔙", callback_data="adm"); await cb.message.edit_text(t or "Trống", parse_mode="HTML", reply_markup=k.as_markup())
@dp.message(Command("cong"))
async def cong(m, state: FSMContext):
    if not adm(m.from_user.id): return
    await state.clear()
    p = m.text.split()
    if len(p) != 3 or not p[1].isdigit() or not p[2].isdigit(): return await m.answer("Cú pháp: <code>/cong ID Số_Tiền</code>", parse_mode="HTML")
    uid, a = int(p[1]), int(p[2])
    if not await one("SELECT 1 FROM u WHERE id=?", (uid,)): await q("INSERT INTO u (id, uname, fname) VALUES (?,?,?)", (uid, "", ""))
    await q("UPDATE u SET bal=bal+?, total_dep=total_dep+? WHERE id=?", (a, a, uid))
    await q("INSERT INTO dep (uid, amt, content, status) VALUES (?,?,?,'DONE')", (uid, a, f"ADMIN_CONG"))
    try: b = (await one("SELECT bal FROM u WHERE id=?", (uid,)))[0]; await m.bot.send_message(uid, f"✅ <b>BIẾN ĐỘNG SỐ DƯ</b>\n💵 +<b>{a:,}đ</b>\n💰 Số dư: <b>{b:,}đ</b>", parse_mode="HTML")
    except: pass
    await m.answer(f"✅ Đã cộng <b>{a:,}đ</b> cho <code>{uid}</code>.", parse_mode="HTML")
@dp.message(Command("tru"))
async def tru(m):
    if not adm(m.from_user.id): return
    p = m.text.split()
    if len(p) != 3 or not p[1].isdigit() or not p[2].isdigit(): return await m.answer("Cú pháp: <code>/tru ID Số_Tiền</code>", parse_mode="HTML")
    await q("UPDATE u SET bal=bal-? WHERE id=?", (int(p[2]), int(p[1]))); await m.answer(f"✅ Đã trừ <b>{int(p[2]):,}đ</b> của <code>{p[1]}</code>.", parse_mode="HTML")
from aiohttp import web

async def dummy_web_server():
    async def handle(request):
        return web.Response(text="Bot is running!")
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()

async def main(): 
    await init() 
    asyncio.create_task(dummy_web_server()) 
    print("=== BOT ĐANG CHẠY ===") 
    await dp.start_polling(BOT)

if __name__ == "__main__": asyncio.run(main())
