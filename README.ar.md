# Trading AI Angie (الدليل العربي)

Trading AI Angie هو مشروع تداول ذكي متكامل (Full-Stack) يجمع بين:
- Backend مبني على FastAPI لإدارة بيانات السوق، توليد الإشارات، التحقق من المخاطر، وتنفيذ الأوامر.
- Frontend مبني على React + Vite لمتابعة السوق والإشارات والصفقات وحالة النظام.
- Interactive Brokers (IBKR) كمزود الوساطة ومصدر البيانات السوقية.

## القواعد الأساسية للمشروع

تم بناء المشروع على القواعد التالية:

1. تصميم Backend مقسم إلى وحدات حسب المجال
- `market_data`: لقطات الأسعار، التاريخ، والسعر المباشر.
- `angie_engine`: توليد الإشارة والتنسيق بين الوحدات.
- `risk_manager`: التحقق من المخاطر قبل التنفيذ.
- `order_executor`: إرسال الأوامر إلى IBKR واسترجاع التنفيذات.
- `database`: حفظ البيانات وعمليات CRUD للصفقات والإعدادات والإشارات.

2. فصل المسؤوليات
- توليد الإشارة منفصل عن المخاطر ومنفصل عن التنفيذ.
- لا يتم تنفيذ أي إشارة قبل اجتياز فحص المخاطر.

3. أولوية الحفظ (Persistence-first)
- يتم حفظ الأحداث المهمة (الأسعار، الإشارات، الصفقات، الإعدادات) لضمان التتبع والتحليل.

4. تكامل وسيط واحد
- النظام مضبوط على `IBKR فقط`.
- لا توجد تبعيات Alpaca في كود الـ Backend أو الإعدادات.

5. التحقق عبر Schemas
- جميع المدخلات والمخرجات تمر عبر Pydantic للتحقق من الصحة.

6. سهولة التطوير المحلي
- تشغيل Backend وFrontend بشكل مستقل لتسريع التطوير والاختبار.

## مهام الذكاء الاصطناعي في التداول الذكي

محرك الذكاء (`Angie Engine`) يقوم بالمهام التالية:

1. توليد الإشارات
- ينتج قرار `buy` أو `sell` أو `hold` من آخر بيانات السوق.
- يرجع `confidence` و`change_pct` وسبب القرار `reason`.

2. مقارنة الحركة بالعتبات
- يقارن تغير السعر بعتبات الاستراتيجية (مثل `jump_threshold`).

3. تمرير الإشارة على إدارة المخاطر
- أي إشارة قابلة للتنفيذ تمر على `risk_manager` قبل إرسال أمر.

4. ضبط حجم المركز
- الاعتماد على كمية معتمدة من منطق المخاطر بدل كمية ثابتة عشوائية.

5. إعدادات الأمان للأوامر
- احتساب `stop_loss` و`trailing_stop` حسب الإعدادات الحالية.

6. قابلية التدقيق
- حفظ الإشارات والصفقات لقياس الأداء وتحسين الاستراتيجية لاحقًا.

## المعمارية

```text
Frontend (React/Vite)
  |
  | HTTP (REST)
  v
Backend (FastAPI)
  |- /market-data     -> أسعار IBKR + حفظ اللقطات + اسم الشركة
  |- /angie-engine    -> توليد الإشارات + التنسيق
  |- /risk_manager    -> فحوصات المخاطر قبل التنفيذ
  |- /order-executor  -> تنفيذ الأوامر وجلب التنفيذات من IBKR
  |- /database        -> حفظ الإعدادات/الصفقات/الإشارات
  |
  +--> Database (تُضبط عبر ANGIE_DATABASE_URL)
  +--> IBKR Gateway/TWS (host/port/client ID)
```

## أهم الـ API Endpoints

النظام:
- `GET /health`
- `GET /ib-connection-test`

بيانات السوق:
- `GET /market-data/symbols`
- `GET /market-data/live/{symbol}?save=true|false`
- `GET /market-data/snapshot/{symbol}`
- `GET /market-data/history/{symbol}`
- `GET /market-data/company/{symbol}`
- `POST /market-data/snapshot`

محرك الإشارات:
- `POST /angie-engine/signal`

إدارة المخاطر:
- `POST /risk_manager/check`

الأوامر والتنفيذات:
- `POST /order-executor/order`
- `GET /order-executor/orders`
- `GET /order-executor/executions`

قاعدة البيانات:
- `GET /database/health`
- `GET /database/trades`
- `GET /database/trades/{trade_id}`
- `POST /database/trades`
- `PATCH /database/trades/{trade_id}`
- `GET /database/settings/current`
- `PUT /database/settings/current`
- `GET /database/signals`

## هيكل المستودع

```text
backend/
  app/
    core/
    modules/
      angie_engine/
      database/
      market_data/
      order_executor/
      risk_manager/
  alembic/
  tests/

frontend/
  src/
    components/
```

## التشغيل المحلي

المتطلبات:
- Python 3.14+
- Node.js 18+
- تشغيل IBKR Gateway أو TWS مع تفعيل API

تشغيل Backend:
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

تشغيل Frontend:
```powershell
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

روابط التشغيل:
- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

## الإعدادات

تُقرأ الإعدادات من `backend/.env` باستخدام بادئة `ANGIE_`.

متغيرات مهمة:
- `ANGIE_IB_ENABLED=true`
- `ANGIE_IB_HOST=127.0.0.1`
- `ANGIE_IB_PORT=4001`
- `ANGIE_IB_CLIENT_ID=1`
- `ANGIE_DATABASE_URL=...`

ملاحظة:
- الإعداد الافتراضي في الكود لقاعدة البيانات هو PostgreSQL، لكن يمكن أن يغيّره ملف `.env` المحلي (مثل SQLite).

## ملاحظات تشغيل

1. تعارض IBKR Client ID
- إذا كان نفس `client ID` مستخدمًا في جلسة أخرى قد تظهر إعادة محاولات للاتصال.
- يُفضَّل إبقاء جلسات API نظيفة وتجنب التكرار.

2. توفر السعر المباشر
- عند غياب tick مباشر من IBKR يمكن استخدام fallback تاريخي من IBKR نفسه.

3. مؤشرات الحالة في الواجهة
- يتم إظهار حالة Backend وحالة Broker بشكل منفصل.

## تنبيه مهم

هذا المشروع مخصص للتطوير والبحث.
لا تقم بتشغيل تداول آلي على بيئة إنتاج بدون:
- ضوابط مخاطرة صارمة،
- مراقبة قوية،
- إجراءات إيقاف آمن،
- وحماية مناسبة من جهة الوسيط.
