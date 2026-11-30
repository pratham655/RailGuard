package com.railguard.android.ui.emergency

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun EmergencyScreen(
    onBack: () -> Unit
) {
    val context = LocalContext.current
    var pendingCallNumber by remember { mutableStateOf<String?>(null) }
    var pendingCallLabel by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF090D16))
            .padding(16.dp)
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth()
        ) {
            TextButton(onClick = onBack) {
                Text("← Back", color = Color(0xFF60A5FA))
            }
            Spacer(modifier = Modifier.weight(1f))
            Text(
                text = "Emergency & Safety",
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
            Spacer(modifier = Modifier.weight(1f))
        }

        Spacer(modifier = Modifier.height(14.dp))

        // SOS Banner
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF450A0A)),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "PASSENGER EMERGENCY MODE",
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Black,
                    color = Color(0xFFF87171),
                    letterSpacing = 1.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Verified 24x7 Government & Railway Helplines. Requires confirmation before calling.",
                    color = Color(0xFFFEE2E2),
                    fontSize = 12.sp
                )
            }
        }

        Spacer(modifier = Modifier.height(18.dp))

        // RailMadad 139 Card
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF11192E)),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier
                .fillMaxWidth()
                .clickable {
                    pendingCallNumber = "139"
                    pendingCallLabel = "Indian Railways Security & Assistance (RailMadad)"
                }
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text("RAILWAY HELPLINE", fontSize = 10.sp, color = Color(0xFF60A5FA), fontWeight = FontWeight.Bold)
                    Text("RailMadad Security (139)", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color.White)
                    Text("Security escort, TTE, seat disputes, medical", fontSize = 11.sp, color = Color(0xFF9CA3AF))
                }
                Text("139", fontSize = 24.sp, fontWeight = FontWeight.Black, color = Color(0xFF60A5FA))
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        // ERSS 112 Card
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF1E1010)),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier
                .fillMaxWidth()
                .clickable {
                    pendingCallNumber = "112"
                    pendingCallLabel = "National Emergency & Police (ERSS)"
                }
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text("POLICE / POLICE ESCORT", fontSize = 10.sp, color = Color(0xFFF87171), fontWeight = FontWeight.Bold)
                    Text("National Police Emergency (112)", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color.White)
                    Text("Threats, violence, theft or immediate danger", fontSize = 11.sp, color = Color(0xFF9CA3AF))
                }
                Text("112", fontSize = 24.sp, fontWeight = FontWeight.Black, color = Color(0xFFF87171))
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        // Ambulance 102 Card
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF0F1E19)),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier
                .fillMaxWidth()
                .clickable {
                    pendingCallNumber = "102"
                    pendingCallLabel = "National Ambulance Service"
                }
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text("MEDICAL / AMBULANCE", fontSize = 10.sp, color = Color(0xFF34D399), fontWeight = FontWeight.Bold)
                    Text("National Ambulance (102)", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color.White)
                    Text("Medical assistance at upcoming junction", fontSize = 11.sp, color = Color(0xFF9CA3AF))
                }
                Text("102", fontSize = 24.sp, fontWeight = FontWeight.Black, color = Color(0xFF34D399))
            }
        }

        Spacer(modifier = Modifier.height(16.dp))

        // Seat Dispute Notice
        Card(
            colors = CardDefaults.cardColors(containerColor = Color(0xFF1C1917)),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "Seat / Berth Dispute Advice",
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFFFBBF24),
                    fontSize = 13.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Do not physically confront or argue with any passenger. Contact the TTE in your coach or dial 139 for RailMadad staff intervention.",
                    color = Color(0xFFD1D5DB),
                    fontSize = 12.sp
                )
            }
        }

        // Accidental Call Confirmation Dialog
        if (pendingCallNumber != null) {
            AlertDialog(
                onDismissRequest = {
                    pendingCallNumber = null
                    pendingCallLabel = null
                },
                title = {
                    Text("Confirm Emergency Call", fontWeight = FontWeight.Bold)
                },
                text = {
                    Text("Are you sure you want to call ${pendingCallLabel ?: ""} (${pendingCallNumber ?: ""})?")
                },
                confirmButton = {
                    Button(
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFDC2626)),
                        onClick = {
                            val intent = Intent(Intent.ACTION_DIAL, Uri.parse("tel:$pendingCallNumber"))
                            context.startActivity(intent)
                            pendingCallNumber = null
                            pendingCallLabel = null
                        }
                    ) {
                        Text("Yes, Call Now", fontWeight = FontWeight.Bold)
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = {
                            pendingCallNumber = null
                            pendingCallLabel = null
                        }
                    ) {
                        Text("Cancel")
                    }
                }
            )
        }
    }
}
