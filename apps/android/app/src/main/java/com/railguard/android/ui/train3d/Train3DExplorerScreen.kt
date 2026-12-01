package com.railguard.android.ui.train3d

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.cos
import kotlin.math.sin

@Composable
fun Train3DExplorerScreen(
    bookedCoach: String = "B4",
    bookedBerth: Int = 34,
    onBack: () -> Unit
) {
    var mode by remember { mutableStateOf<String>("EXTERIOR") } // "EXTERIOR", "INTERIOR", "2D"
    var selectedCoach by remember { mutableStateOf(bookedCoach) }
    var selectedBerth by remember { mutableStateOf(bookedBerth) }

    // 3D Orbit Angles and Zoom
    var rotationY by remember { mutableFloatStateOf(25f) }
    var rotationX by remember { mutableFloatStateOf(15f) }
    var zoomScale by remember { mutableFloatStateOf(1.0f) }

    val coachSequence = listOf("WAP-7", "EOG", "B1", "B2", "B3", "B4", "B5", "B6", "PC", "M1", "A1", "H1")

    val berths = remember {
        (1..72).map { num ->
            val idx = (num - 1) % 8
            val types = listOf("LOWER", "MIDDLE", "UPPER", "LOWER", "MIDDLE", "UPPER", "SIDE_LOWER", "SIDE_UPPER")
            BerthInfo(
                number = num,
                type = types[idx],
                cabin = ((num - 1) / 8) + 1,
                isBooked = num == bookedBerth
            )
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFFF8FAFC))
            .padding(16.dp)
    ) {
        // Header
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            TextButton(onClick = onBack) {
                Text("← Back", color = Color(0xFF0284C7), fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            }
            Text(
                text = "Schematic Coach Explorer",
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                color = Color(0xFF0F172A)
            )
            Surface(
                color = Color(0xFFE0F2FE),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text(
                    text = "Coach $bookedCoach • Berth $bookedBerth",
                    color = Color(0xFF0369A1),
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                )
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        // Mode Switcher Tabs
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(Color(0xFFE2E8F0), shape = RoundedCornerShape(12.dp))
                .padding(4.dp),
            horizontalArrangement = Arrangement.SpaceEvenly
        ) {
            ModeTabItem(title = "Exterior 3D", isSelected = mode == "EXTERIOR") { mode = "EXTERIOR" }
            ModeTabItem(title = "Interior 3D", isSelected = mode == "INTERIOR") { mode = "INTERIOR" }
            ModeTabItem(title = "Accessible 2D", isSelected = mode == "2D") { mode = "2D" }
        }

        Spacer(modifier = Modifier.height(12.dp))

        if (mode == "EXTERIOR") {
            // Coach Rake Sequence Selector
            Text(
                text = "COACH SEQUENCE (TAP COACH TO FOCUS 3D VIEW):",
                color = Color(0xFF9CA3AF),
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold
            )
            Spacer(modifier = Modifier.height(6.dp))
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                coachSequence.forEach { coach ->
                    val isMyCoach = coach == bookedCoach
                    val isCurrent = coach == selectedCoach
                    Surface(
                        onClick = { selectedCoach = coach },
                        shape = RoundedCornerShape(8.dp),
                        color = when {
                            isMyCoach -> Color(0xFF1D4ED8)
                            isCurrent -> Color(0xFF374151)
                            else -> Color(0xFF1F2937)
                        },
                        border = if (isMyCoach) androidx.compose.foundation.BorderStroke(1.5.dp, Color(0xFF60A5FA)) else null,
                        modifier = Modifier.padding(vertical = 2.dp)
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                        ) {
                            Text(
                                text = coach,
                                color = Color.White,
                                fontWeight = FontWeight.Bold,
                                fontSize = 12.sp
                            )
                            if (isMyCoach) {
                                Text(
                                    text = "Booked",
                                    color = Color(0xFF93C5FD),
                                    fontSize = 8.sp,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(12.dp))

            // 3D Canvas Area (Exterior Interactive Projection)
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .background(Color(0xFF0C1322), shape = RoundedCornerShape(16.dp))
                    .border(1.dp, Color(0xFF1E3A8A), shape = RoundedCornerShape(16.dp))
                    .pointerInput(Unit) {
                        detectDragGestures { change, dragAmount ->
                            change.consume()
                            rotationY += dragAmount.x * 0.4f
                            rotationX = (rotationX - dragAmount.y * 0.4f).coerceIn(-45f, 45f)
                        }
                    }
            ) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    val w = size.width
                    val h = size.height
                    val cx = w / 2
                    val cy = h / 2

                    // Draw Railway Track
                    drawLine(
                        color = Color(0xFF374151),
                        start = Offset(cx - 180f, cy + 90f),
                        end = Offset(cx + 180f, cy + 90f),
                        strokeWidth = 4f
                    )
                    drawLine(
                        color = Color(0xFF374151),
                        start = Offset(cx - 160f, cy + 110f),
                        end = Offset(cx + 200f, cy + 110f),
                        strokeWidth = 4f
                    )

                    // 3D Projected Box for Coach
                    val radY = Math.toRadians(rotationY.toDouble())
                    val radX = Math.toRadians(rotationX.toDouble())
                    val length = 220f * zoomScale
                    val height = 90f * zoomScale
                    val width = 80f * zoomScale

                    val cosY = cos(radY).toFloat()
                    val sinY = sin(radY).toFloat()

                    val isHighlighted = selectedCoach == bookedCoach

                    // Front face
                    val frontColor = if (isHighlighted) Color(0xFF2563EB) else Color(0xFF1E293B)
                    val roofColor = if (isHighlighted) Color(0xFF3B82F6) else Color(0xFF334155)

                    // Draw Isometric Coach Silhouette
                    val p1 = Offset(cx - (length / 2) * cosY, cy - (height / 2))
                    val p2 = Offset(cx + (length / 2) * cosY, cy - (height / 2))
                    val p3 = Offset(cx + (length / 2) * cosY + sinY * 40f, cy + (height / 2))
                    val p4 = Offset(cx - (length / 2) * cosY + sinY * 40f, cy + (height / 2))

                    val coachPath = Path().apply {
                        moveTo(p1.x, p1.y)
                        lineTo(p2.x, p2.y)
                        lineTo(p3.x, p3.y)
                        lineTo(p4.x, p4.y)
                        close()
                    }
                    drawPath(coachPath, color = frontColor)
                    drawPath(coachPath, color = if (isHighlighted) Color(0xFF60A5FA) else Color(0xFF64748B), style = Stroke(width = 2f))

                    // Windows strip
                    drawRect(
                        color = Color(0xFF0F172A),
                        topLeft = Offset(cx - (length / 2) * cosY + 20f, cy - 15f),
                        size = Size((length - 40f).coerceAtLeast(10f), 24f)
                    )

                    // Wheels / Bogies
                    drawCircle(color = Color(0xFF1E293B), radius = 16f, center = Offset(cx - (length / 2) * cosY + 35f, cy + (height / 2) + 16f))
                    drawCircle(color = Color(0xFF1E293B), radius = 16f, center = Offset(cx + (length / 2) * cosY - 35f, cy + (height / 2) + 16f))
                }

                // Overlay Controls
                Column(
                    modifier = Modifier
                        .align(Alignment.TopStart)
                        .padding(12.dp)
                ) {
                    Text(
                        text = "Viewing: $selectedCoach (${if (selectedCoach == bookedCoach) "Passenger Booked Coach" else "Standard Rake"})",
                        color = Color.White,
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.sp
                    )
                    Text(
                        text = "Drag to rotate 360° • Pinch / buttons to zoom",
                        color = Color(0xFF94A3B8),
                        fontSize = 10.sp
                    )
                }

                Row(
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    FilledTonalButton(
                        onClick = { zoomScale = (zoomScale + 0.15f).coerceAtMost(1.8f) },
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                        modifier = Modifier.height(32.dp)
                    ) {
                        Text("+ Zoom", fontSize = 11.sp)
                    }
                    FilledTonalButton(
                        onClick = { zoomScale = (zoomScale - 0.15f).coerceAtLeast(0.6f) },
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                        modifier = Modifier.height(32.dp)
                    ) {
                        Text("- Zoom", fontSize = 11.sp)
                    }
                    FilledTonalButton(
                        onClick = {
                            rotationY = 25f
                            rotationX = 15f
                            zoomScale = 1.0f
                        },
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                        modifier = Modifier.height(32.dp)
                    ) {
                        Text("Reset", fontSize = 11.sp)
                    }
                }
            }

            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = "DISCLAIMER: 3D model represents approximate LHB rake geometry. Actual train formation may vary.",
                color = Color(0xFF64748B),
                fontSize = 9.sp
            )

        } else if (mode == "INTERIOR") {
            // Interior 3D Cutaway Mode
            Card(
                colors = CardDefaults.cardColors(containerColor = Color(0xFF11192E)),
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(12.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text("FIND MY BERTH FOCUS", fontSize = 10.sp, color = Color(0xFF60A5FA), fontWeight = FontWeight.Bold)
                        Text("Berth $bookedBerth • Side Lower (Cabin 5)", fontSize = 15.sp, fontWeight = FontWeight.Black, color = Color.White)
                    }
                    Button(
                        onClick = { selectedBerth = bookedBerth },
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2563EB)),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text("Center View", fontSize = 11.sp)
                    }
                }
            }

            Spacer(modifier = Modifier.height(12.dp))

            // Interior Canvas Cutaway
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .background(Color(0xFF0A0F1D), shape = RoundedCornerShape(16.dp))
                    .border(1.dp, Color(0xFF1E3A8A), shape = RoundedCornerShape(16.dp))
                    .padding(12.dp)
            ) {
                Column(modifier = Modifier.fillMaxSize()) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text("🚪 Front Entry & Washroom", fontSize = 10.sp, color = Color(0xFFF59E0B))
                        Text("72-BERTH LHB 3AC CABIN CUTAWAY", fontSize = 10.sp, color = Color.White, fontWeight = FontWeight.Bold)
                        Text("Rear Washroom 🚪", fontSize = 10.sp, color = Color(0xFFF59E0B))
                    }

                    Spacer(modifier = Modifier.height(10.dp))

                    // 9 Cabins Cutaway Visualizer
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .weight(1f)
                            .horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        (1..9).forEach { cabinNum ->
                            val cabinStart = (cabinNum - 1) * 8 + 1
                            val cabinEnd = cabinNum * 8
                            val hasMyBerth = bookedBerth in cabinStart..cabinEnd

                            Card(
                                colors = CardDefaults.cardColors(
                                    containerColor = if (hasMyBerth) Color(0xFF1E3A8A) else Color(0xFF1F2937)
                                ),
                                border = if (hasMyBerth) androidx.compose.foundation.BorderStroke(1.5.dp, Color(0xFF60A5FA)) else null,
                                shape = RoundedCornerShape(10.dp),
                                modifier = Modifier
                                    .width(130.dp)
                                    .fillMaxHeight()
                            ) {
                                Column(
                                    modifier = Modifier
                                        .fillMaxSize()
                                        .padding(8.dp),
                                    verticalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween
                                    ) {
                                        Text("Cabin $cabinNum", fontWeight = FontWeight.Bold, color = Color.White, fontSize = 11.sp)
                                        if (hasMyBerth) Text("⭐ My Cabin", fontSize = 9.sp, color = Color(0xFF93C5FD), fontWeight = FontWeight.Bold)
                                    }

                                    // Berth Pills in this cabin
                                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                        (cabinStart..cabinEnd).forEach { bNum ->
                                            val b = berths.firstOrNull { it.number == bNum }
                                            if (b != null) {
                                                Surface(
                                                    onClick = { selectedBerth = b.number },
                                                    shape = RoundedCornerShape(4.dp),
                                                    color = when {
                                                        b.number == bookedBerth -> Color(0xFF3B82F6)
                                                        b.number == selectedBerth -> Color(0xFF475569)
                                                        else -> Color(0xFF111827)
                                                    },
                                                    modifier = Modifier.fillMaxWidth()
                                                ) {
                                                    Row(
                                                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                                                        horizontalArrangement = Arrangement.SpaceBetween
                                                    ) {
                                                        Text("#${b.number}", fontSize = 10.sp, color = Color.White, fontWeight = FontWeight.Bold)
                                                        Text(b.type.take(2), fontSize = 9.sp, color = Color(0xFFCBD5E1))
                                                    }
                                                }
                                            }
                                        }
                                    }

                                    Text("⚡ 220V Charging", fontSize = 8.sp, color = Color(0xFF10B981))
                                }
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(10.dp))

            // Inspecting Berth Card
            val activeB = berths.firstOrNull { it.number == selectedBerth } ?: berths[0]
            Card(
                colors = CardDefaults.cardColors(containerColor = Color(0xFF111827)),
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text("INSPECTING BERTH #${activeB.number}", fontSize = 10.sp, color = Color(0xFF60A5FA), fontWeight = FontWeight.Bold)
                    Text("${activeB.type} Berth • Cabin ${activeB.cabin}", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = Color.White)
                    Text("Standard LHB panoramic window • 220V socket access • Under-berth luggage space", fontSize = 11.sp, color = Color(0xFF9CA3AF))
                }
            }

        } else {
            // Accessible 2D Layout Grid Fallback
            Text(
                text = "FULL COACH 72-BERTH ACCESSIBLE 2D GRID:",
                color = Color(0xFF9CA3AF),
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold
            )
            Spacer(modifier = Modifier.height(8.dp))

            LazyVerticalGrid(
                columns = GridCells.Fixed(8),
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f),
                horizontalArrangement = Arrangement.spacedBy(4.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                items(berths) { b ->
                    Surface(
                        onClick = { selectedBerth = b.number },
                        shape = RoundedCornerShape(6.dp),
                        color = when {
                            b.number == bookedBerth -> Color(0xFF2563EB)
                            b.number == selectedBerth -> Color(0xFF475569)
                            else -> Color(0xFF1F2937)
                        },
                        border = if (b.number == bookedBerth) androidx.compose.foundation.BorderStroke(1.5.dp, Color(0xFF93C5FD)) else null
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            modifier = Modifier.padding(4.dp)
                        ) {
                            Text("${b.number}", fontWeight = FontWeight.Bold, fontSize = 11.sp, color = Color.White)
                            Text(b.type.take(2), fontSize = 8.sp, color = Color(0xFF94A3B8))
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(10.dp))
            val activeB = berths.firstOrNull { it.number == selectedBerth } ?: berths[0]
            Card(
                colors = CardDefaults.cardColors(containerColor = Color(0xFF111827)),
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text("BERTH #${activeB.number}: ${activeB.type}", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = Color.White)
                    Text("Cabin ${activeB.cabin} • Accessible 2D Matrix View", fontSize = 11.sp, color = Color(0xFF9CA3AF))
                }
            }
        }
    }
}

data class BerthInfo(
    val number: Int,
    val type: String,
    val cabin: Int,
    val isBooked: Boolean
)

@Composable
fun RowScope.ModeTabItem(title: String, isSelected: Boolean, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(8.dp),
        color = if (isSelected) Color(0xFF0284C7) else Color.Transparent,
        modifier = Modifier.weight(1f)
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier.padding(vertical = 8.dp)
        ) {
            Text(
                text = title,
                color = if (isSelected) Color.White else Color(0xFF475569),
                fontSize = 12.sp,
                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium
            )
        }
    }
}
