package app.maalu.ui.components

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import app.maalu.R
import app.maalu.data.BankBrand

// the colours are the banks' own, as on the web
private val BankBrand.color get() = when (this) { BankBrand.Mib -> Color(0xFF006A4D); BankBrand.Bml -> Color(0xFFE21B23) }
private val BankBrand.logo get() = when (this) { BankBrand.Mib -> R.drawable.bank_mib; BankBrand.Bml -> R.drawable.bank_bml }

/** An account's picture when its bank has a logo: the logo on a circle of the bank's colour. */
@Composable
fun BankAvatar(brand: BankBrand, modifier: Modifier = Modifier) {
    Box(modifier.size(36.dp).clip(CircleShape).background(brand.color), contentAlignment = Alignment.Center) {
        // inset, so the circle does not cut into the square logo; it stands for the bank's name, so it is read out
        // MIB's logo is a white tile, which looks larger than BML's mark on its own red
        val size = if (brand == BankBrand.Mib) 20.dp else 24.dp
        Image(painterResource(brand.logo), contentDescription = brand.name.uppercase(), modifier = Modifier.size(size).clip(RoundedCornerShape(4.dp)))
    }
}
