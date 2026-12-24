import pathlib

FILES = {}

FILES[".gitignore"] = r'''
.gradle/
build/
local.properties
*.iml
.idea/
'''

FILES["settings.gradle.kts"] = r'''
pluginManagement {
    repositories { google(); mavenCentral(); gradlePluginPortal() }
}
dependencyResolutionManagement {
    repositories { google(); mavenCentral() }
}
rootProject.name = "DurakBot"
include(":app")
'''

FILES["build.gradle.kts"] = r'''
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
}
'''

FILES["gradle.properties"] = r'''
org.gradle.jvmargs=-Xmx2048m
android.useAndroidX=true
kotlin.code.style=official
'''

FILES[".github/workflows/build.yml"] = r'''
name: build
on: [push, workflow_dispatch]
jobs:
  apk:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: android-actions/setup-android@v3
      - run: sdkmanager "platforms;android-34" "build-tools;34.0.0"
      - uses: gradle/actions/setup-gradle@v4
        with:
          gradle-version: '8.9'
      - run: python make.py
      - run: gradle assembleDebug --no-daemon
      - uses: actions/upload-artifact@v4
        with:
          name: app-debug
          path: app/build/outputs/apk/debug/app-debug.apk
'''

FILES["app/build.gradle.kts"] = r'''
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.venice.durakbot"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.venice.durakbot"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes { release { isMinifyEnabled = false } }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-service:2.8.4")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
}
'''

FILES["app/src/main/AndroidManifest.xml"] = r'''
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.WAKE_LOCK" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

    <application
        android:allowBackup="true"
        android:label="DurakBot"
        android:usesCleartextTraffic="true"
        android:supportsRtl="true"
        android:theme="@style/Theme.AppCompat.DayNight.NoActionBar">

        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:configChanges="orientation|screenSize|keyboardHidden">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <service
            android:name=".BotService"
            android:exported="false"
            android:foregroundServiceType="dataSync" />
    </application>
</manifest>
'''

FILES["app/src/main/res/values/strings.xml"] = r'''
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">DurakBot</string>
</resources>
'''

FILES["app/src/main/res/layout/activity_main.xml"] = r'''
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:padding="8dp"
        android:gravity="center_vertical">

        <Button
            android:id="@+id/start"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="Старт" />

        <TextView
            android:id="@+id/status"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:paddingStart="12dp"
            android:text="Готов" />

        <Button
            android:id="@+id/settingsBtn"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="Настр." />
    </LinearLayout>

    <WebView
        android:id="@+id/web"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />
</LinearLayout>
'''

FILES["app/src/main/java/com/venice/durakbot/Engine.kt"] = r'''
package com.venice.durakbot

import kotlin.random.Random

enum class Suit { CLUBS, DIAMONDS, HEARTS, SPADES }
enum class Rank { SIX, SEVEN, EIGHT, NINE, TEN, JACK, QUEEN, KING, ACE }

data class Card(val rank: Rank, val suit: Suit) {
    fun beats(o: Card, trump: Suit): Boolean =
        (suit == o.suit && rank.ordinal > o.rank.ordinal) ||
        (suit == trump && o.suit != trump)

    val value: Int get() = rank.ordinal
}

sealed class Move {
    data class Attack(val c: Card) : Move()
    data class Defend(val c: Card) : Move()
    data class Transfer(val c: Card) : Move()
    object Take : Move()
    object Done : Move()

    val card: Card?
        get() = when (this) {
            is Attack -> c
            is Defend -> c
            is Transfer -> c
            else -> null
        }
}

const val MAX_TABLE = 6

data class State(
    val hands: List<MutableList<Card>>,
    val deck: MutableList<Card>,
    val trump: Suit,
    val table: MutableList<MutableList<Card?>>,
    var attacker: Int = 0,
    var defender: Int = 1,
    var turn: Int = 0,
    var pendingTake: Boolean = false,
    var round: Int = 0,
    val transferEnabled: Boolean = true,
) {
    fun other(p: Int) = 1 - p

    fun legal(p: Int): List<Move> {
        if (p == attacker) {
            val ranks = table.mapNotNull { it[0]?.rank }.toSet()
            val canAdd = table.size < MAX_TABLE && hands[defender].size > table.size
            if (pendingTake) {
                if (!canAdd) return listOf(Move.Done)
                return hands[p].filter { it.rank in ranks }.map { Move.Attack(it) } + Move.Done
            }
            if (table.isEmpty()) return hands[p].map { Move.Attack(it) }
            if (table.all { it[1] != null }) {
                if (!canAdd) return listOf(Move.Done)
                return hands[p].filter { it.rank in ranks }.map { Move.Attack(it) } + Move.Done
            }
            return emptyList()
        }
        val pair = table.firstOrNull { it[1] == null } ?: return listOf(Move.Done)
        val atk = pair[0] ?: return listOf(Move.Done)
        val moves = hands[p].filter { it.beats(atk, trump) }
            .map { Move.Defend(it) }.toMutableList()
        if (transferEnabled && table.size == 1 && hands[attacker].isNotEmpty()) {
            moves += hands[p].filter { it.rank == atk.rank }.map { Move.Transfer(it) }
        }
        moves += Move.Take
        return moves
    }

    fun applying(m: Move): State {
        val h = hands.map { it.toMutableList() }
        val t = table.map { it.toMutableList() }
        val d = deck.toMutableList()
        val s = State(h, d, trump, t, attacker, defender, turn, pendingTake, round, transferEnabled)
        when (m) {
            is Move.Attack -> {
                t.add(arrayListOf(m.c, null))
                h[attacker].remove(m.c)
                s.turn = defender
            }
            is Move.Defend -> {
                h[defender].remove(m.c)
                t.firstOrNull { it[1] == null }?.set(1, m.c)
                s.turn = attacker
            }
            is Move.Transfer -> {
                h[defender].remove(m.c)
                t.add(arrayListOf(m.c, null))
                val tmp = s.attacker
                s.attacker = s.defender
                s.defender = tmp
                s.turn = s.defender
            }
            is Move.Take -> {
                s.pendingTake = true
                s.turn = attacker
            }
            is Move.Done -> s.finish(s.pendingTake)
        }
        return s
    }

    private fun finish(taken: Boolean) {
        if (taken) {
            table.forEach { p -> p.forEach { c -> if (c != null) hands[defender].add(c) } }
        }
        table.clear()
        pendingTake = false
        val first = if (taken) defender else attacker
        for (p in listOf(first, other(first))) {
            while (hands[p].size < 6 && deck.isNotEmpty()) hands[p].add(deck.removeAt(deck.lastIndex))
        }
        val tmp = attacker
        attacker = defender
        defender = tmp
        turn = attacker
        round++
    }

    fun terminal(): Int? {
        if (table.isNotEmpty() || deck.isNotEmpty()) return null
        if (hands[0].isEmpty()) return 1
        if (hands[1].isEmpty()) return 0
        return null
    }

    fun evaluate(p: Int): Double {
        terminal()?.let { return if (it == p) 1000.0 else -1000.0 }
        fun score(list: List<Card>) = list.sumOf { it.value + if (it.suit == trump) 10 else 0 }
        var sc = (score(hands[p]) - score(hands[other(p)])).toDouble()
        if (deck.isEmpty()) sc += 4.0 * (hands[other(p)].size - hands[p].size)
        return sc
    }
}

fun determinize(s: State, p: Int): State {
    val unknown = (s.deck + s.hands[s.other(p)]).toMutableList()
    unknown.shuffle(Random.Default)
    val n = s.hands[s.other(p)].size
    val opp = ArrayList(unknown.take(n))
    val deck = ArrayList(unknown.drop(n))
    return State(
        mutableListOf(s.hands[0].toMutableList(), opp),
        deck,
        s.trump,
        s.table.map { it.toMutableList() }.toMutableList(),
        s.attacker, s.defender, s.turn, s.pendingTake, s.round, s.transferEnabled
    )
}

fun greedy(s: State, p: Int): Move {
    val mv = s.legal(p)
    if (mv.size == 1) return mv[0]
    if (p == s.attacker) {
        val atk = mv.filterIsInstance<Move.Attack>().sortedBy { it.c.value }
        if (atk.isNotEmpty() && Random.nextInt(10) < 8) return atk[0]
        return mv.last()
    }
    val dfn = mv.filterIsInstance<Move.Defend>().sortedBy { it.c.value }
    if (dfn.isNotEmpty() && (dfn[0].c.value <= 8 || Random.nextInt(10) < 8)) return dfn[0]
    val tr = mv.filterIsInstance<Move.Transfer>()
    if (tr.isNotEmpty() && Random.nextInt(10) < 5) return tr[0]
    return Move.Take
}

fun rollout(s0: State, p: Int): Double {
    var s = s0
    val start = s.round
    while (s.round == start && s.terminal() == null) s = s.applying(greedy(s, s.turn))
    return s.evaluate(p)
}

fun bestMove(s: State, p: Int, samples: Int = 24): Move {
    val mv = s.legal(p)
    if (mv.size <= 1) return mv.firstOrNull() ?: Move.Done
    val score = DoubleArray(mv.size)
    repeat(samples) {
        val d = determinize(s, p)
        mv.forEachIndexed { i, m -> score[i] += rollout(d.applying(m), p) }
    }
    return mv[score.indices.maxBy { score[it] }]
}
'''

FILES["app/src/main/java/com/venice/durakbot/Automation.kt"] = r'''
package com.venice.durakbot

import android.webkit.WebView
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import org.json.JSONArray
import kotlin.coroutines.resume

data class RawCard(val i: Int, val r: Int, val s: Int, val y: Float)

class Automation(private val web: WebView) {

    private suspend fun js(code: String): String = withContext(Dispatchers.Main) {
        suspendCancellableCoroutine { cont ->
            web.evaluateJavascript(code) { res -> cont.resume(res ?: "null") }
        }
    }

    private fun q(s: String) = "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\""

    suspend fun cards(selector: String): List<RawCard> {
        val code = """
            (() => {
              const RANK = {'6':0,'7':1,'8':2,'9':3,'10':4,'t':4,'j':5,'q':6,'k':7,'a':8};
              const SUIT = {'c':0,'d':1,'h':2,'s':3};
              const out = [];
              document.querySelectorAll(${q(selector)}).forEach((el, i) => {
                let r = null, s = null;
                const toks = [];
                el.classList.forEach(c => toks.push(c));
                Object.values(el.dataset || {}).forEach(v => toks.push(v));
                toks.push(el.textContent || '');
                for (let t of toks) {
                  t = String(t).toLowerCase();
                  for (const chunk of [t, t.slice(0,2), t.slice(-2)]) {
                    if (r === null && RANK[chunk] !== undefined) r = RANK[chunk];
                    if (s === null && SUIT[chunk] !== undefined) s = SUIT[chunk];
                  }
                }
                if (r !== null && s !== null)
                  out.push({ i, r, s, y: el.getBoundingClientRect().top });
              });
              return out;
            })()
        """.trimIndent()
        val raw = js(code)
        if (raw.isBlank() || raw == "null") return emptyList()
        val arr = runCatching { JSONArray(raw) }.getOrNull() ?: return emptyList()
        return (0 until arr.length()).mapNotNull { k ->
            val o = arr.optJSONObject(k) ?: return@mapNotNull null
            RawCard(o.optInt("i"), o.optInt("r"), o.optInt("s"), o.optDouble("y").toFloat())
        }
    }

    suspend fun count(selector: String): Int {
        val raw = js("document.querySelectorAll(${q(selector)}).length")
        return raw.toIntOrNull() ?: 0
    }

    suspend fun exists(selector: String) = count(selector) > 0

    suspend fun click(selector: String, index: Int) {
        js("""
            (() => {
              const el = document.querySelectorAll(${q(selector)})[$index];
              if (!el) return false;
              const r = el.getBoundingClientRect();
              const o = { bubbles: true, cancelable: true,
                          clientX: r.left + r.width/2, clientY: r.top + r.height/2 };
              ['pointerdown','mousedown','pointerup','mouseup','click']
                .forEach(t => el.dispatchEvent(new PointerEvent(t, o)));
              return true;
            })()
        """.trimIndent())
    }

    suspend fun clickByText(text: String) {
        js("""
            (() => {
              const el = [...document.querySelectorAll('button,a,div,span')]
                .find(e => e.textContent.trim() === ${q(text)});
              if (!el) return false;
              el.click(); return true;
            })()
        """.trimIndent())
    }
}
'''

FILES["app/src/main/java/com/venice/durakbot/Settings.kt"] = r'''
package com.venice.durakbot

import android.content.Context

class Settings(ctx: Context) {
    private val p = ctx.getSharedPreferences("bot", Context.MODE_PRIVATE)

    var url: String
        get() = p.getString("url", null) ?: "https://www.playok.com/ru/durak/"
        set(v) = p.edit().putString("url", v).apply()

    var selHand: String
        get() = p.getString("selHand", null) ?: "#hand .card"
        set(v) = p.edit().putString("selHand", v).apply()

    var selTable: String
        get() = p.getString("selTable", null) ?: "#table .card"
        set(v) = p.edit().putString("selTable", v).apply()

    var selOpp: String
        get() = p.getString("selOpp", null) ?: "#opp .card"
        set(v) = p.edit().putString("selOpp", v).apply()

    var selDeck: String
        get() = p.getString("selDeck", null) ?: "#deck .card"
        set(v) = p.edit().putString("selDeck", v).apply()

    var selTrump: String
        get() = p.getString("selTrump", null) ?: "#trump .card"
        set(v) = p.edit().putString("selTrump", v).apply()

    var selTake: String
        get() = p.getString("selTake", null) ?: "Взять"
        set(v) = p.edit().putString("selTake", v).apply()

    var selDone: String
        get() = p.getString("selDone", null) ?: "Бито"
        set(v) = p.edit().putString("selDone", v).apply()

    var selJoin: String
        get() = p.getString("selJoin", null) ?: "Играть"
        set(v) = p.edit().putString("selJoin", v).apply()

    var selOver: String
        get() = p.getString("selOver", null) ?: ".gameover"
        set(v) = p.edit().putString("selOver", v).apply()

    var minDelay: Float
        get() = p.getFloat("minDelay", 1.8f)
        set(v) = p.edit().putFloat("minDelay", v).apply()

    var maxDelay: Float
        get() = p.getFloat("maxDelay", 5.5f)
        set(v) = p.edit().putFloat("maxDelay", v).apply()

    var samples: Int
        get() = p.getInt("samples", 24)
        set(v) = p.edit().putInt("samples", v).apply()
}
'''

FILES["app/src/main/java/com/venice/durakbot/BotService.kt"] = r'''
package com.venice.durakbot

import android.app.*
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat

class BotService : Service() {

    private var wake: PowerManager.WakeLock? = null

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, f: Int, id: Int): Int {
        startForeground(1, buildNotification())
        val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
        wake = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "durakbot:bot").apply {
            setReferenceCounted(false)
            acquire(12 * 60 * 60 * 1000L)
        }
        return START_STICKY
    }

    private fun buildNotification(): Notification {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel("bot", "Бот", NotificationManager.IMPORTANCE_LOW)
            (getSystemService(NOTIFICATION_SERVICE) as NotificationManager)
                .createNotificationChannel(ch)
        }
        return NotificationCompat.Builder(this, "bot")
            .setContentTitle("DurakBot работает")
            .setContentText("Играет партии")
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setOngoing(true)
            .build()
    }

    override fun onDestroy() {
        wake?.release()
        super.onDestroy()
    }
}
'''

FILES["app/src/main/java/com/venice/durakbot/MainActivity.kt"] = r'''
package com.venice.durakbot

import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.*
import kotlin.random.Random

class MainActivity : AppCompatActivity() {

    private lateinit var web: WebView
    private lateinit var auto: Automation
    private lateinit var settings: Settings
    private lateinit var status: TextView
    private var job: Job? = null
    private var wins = 0
    private var losses = 0

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        settings = Settings(this)

        web = findViewById(R.id.web)
        status = findViewById(R.id.status)
        auto = Automation(web)

        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            useWideViewPort = true
            loadWithOverviewMode = true
            userAgentString = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 " +
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        CookieManager.getInstance().setAcceptCookie(true)
        web.webViewClient = WebViewClient()

        findViewById<Button>(R.id.start).setOnClickListener { toggle() }
        findViewById<Button>(R.id.settingsBtn).setOnClickListener { showSettings() }

        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission("android.permission.POST_NOTIFICATIONS") !=
            PackageManager.PERMISSION_GRANTED
        ) {
            ActivityCompat.requestPermissions(
                this, arrayOf("android.permission.POST_NOTIFICATIONS"), 1
            )
        }

        web.loadUrl(settings.url)
    }

    private fun toggle() {
        if (job?.isActive == true) stopBot() else startBot()
    }

    private fun startBot() {
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        startForegroundService(Intent(this, BotService::class.java))
        job = lifecycleScope.launch { loop() }
        findViewById<Button>(R.id.start).text = "Стоп"
    }

    private fun stopBot() {
        job?.cancel()
        job = null
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        stopService(Intent(this, BotService::class.java))
        findViewById<Button>(R.id.start).text = "Старт"
        status.text = "Остановлен"
    }

    private suspend fun loop() {
        goto(settings.url)
        while (currentCoroutineContext().isActive) {
            if (auto.exists(settings.selOver)) {
                if (auto.cards(settings.selHand).isEmpty()) wins++ else losses++
                status.text = "Партии: $wins / $losses"
                delay(Random.nextLong(3000, 8000))
                goto(settings.url)
                if (auto.exists(settings.selJoin)) {
                    auto.clickByText(settings.selJoin)
                    delay(3000)
                }
                continue
            }
            if (!auto.exists(settings.selTake) && !auto.exists(settings.selDone)) {
                delay(500)
                continue
            }
            delay(
                Random.nextLong(
                    (settings.minDelay * 1000).toLong(),
                    (settings.maxDelay * 1000).toLong()
                )
            )
            val state = readState() ?: continue
            val me = if (state.attacker == 0) 0 else 1
            val move = withContext(Dispatchers.Default) { bestMove(state, me, settings.samples) }

            val card = move.card
            if (card != null) {
                val hand = auto.cards(settings.selHand)
                hand.firstOrNull { it.r == card.rank.ordinal && it.s == card.suit.ordinal }
                    ?.let { auto.click(settings.selHand, it.i) }
            } else if (move is Move.Take) {
                auto.clickByText(settings.selTake)
            } else {
                auto.clickByText(settings.selDone)
            }
            delay(700)
        }
    }

    private suspend fun readState(): State? {
        val hand = auto.cards(settings.selHand).mapNotNull { toCard(it) }.toMutableList()
        val raw = auto.cards(settings.selTable).sortedBy { it.i }
        val pairs = mutableListOf<MutableList<Card?>>()
        for (rc in raw) {
            val c = toCard(rc) ?: continue
            val last = pairs.lastOrNull()
            if (last != null && last[1] == null && rc.y > 30f) last[1] = c
            else pairs.add(mutableListOf(c, null))
        }
        val opp = auto.count(settings.selOpp)
        val deckCount = auto.count(settings.selDeck)
        val trump = auto.cards(settings.selTrump).firstOrNull()
            ?.let { Suit.values().getOrNull(it.s) } ?: return null
        val filler = Card(Rank.SIX, Suit.CLUBS)
        return State(
            listOf(hand, MutableList(opp) { filler }),
            MutableList(deckCount) { filler },
            trump,
            pairs
        )
    }

    private fun toCard(r: RawCard): Card? {
        val rank = Rank.values().getOrNull(r.r) ?: return null
        val suit = Suit.values().getOrNull(r.s) ?: return null
        return Card(rank, suit)
    }

    private suspend fun goto(url: String) {
        withContext(Dispatchers.Main) { web.loadUrl(url) }
        delay(2500)
    }

    private fun showSettings() {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 32, 48, 32)
        }
        fun field(label: String, get: () -> String, set: (String) -> Unit) {
            box.addView(TextView(this).apply { text = label })
            box.addView(EditText(this).apply {
                setText(get())
                addTextChangedListener(object : android.text.TextWatcher {
                    override fun afterTextChanged(s: android.text.Editable) = set(s.toString())
                    override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                    override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                })
            })
        }
        field("URL", { settings.url }, { settings.url = it })
        field("Рука", { settings.selHand }, { settings.selHand = it })
        field("Стол", { settings.selTable }, { settings.selTable = it })
        field("Рука соперника", { settings.selOpp }, { settings.selOpp = it })
        field("Колода", { settings.selDeck }, { settings.selDeck = it })
        field("Козырь", { settings.selTrump }, { settings.selTrump = it })
        field("Кнопка «Взять»", { settings.selTake }, { settings.selTake = it })
        field("Кнопка «Бито»", { settings.selDone }, { settings.selDone = it })
        field("Кнопка «Играть»", { settings.selJoin }, { settings.selJoin = it })
        field("Конец игры", { settings.selOver }, { settings.selOver = it })

        val scroll = ScrollView(this).apply { addView(box) }
        AlertDialog.Builder(this)
            .setTitle("Настройки")
            .setView(scroll)
            .setPositiveButton("Готово", null)
            .show()
    }
}
'''


def main():
    root = pathlib.Path.cwd()
    for rel, content in FILES.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content.lstrip("\n"), encoding="utf-8")
        print("+", rel)
    print()
    print("Проект развёрнут в:", root)
    print()
    print("Дальше:")
    print("1. Создай на GitHub приватный репозиторий.")
    print("2. Загрузи туда ВСЮ папку, включая .github.")
    print("3. Actions -> build -> Run workflow.")
    print("4. Скачай артефакт app-debug, распакуй, установи apk.")


if __name__ == "__main__":
    main()
