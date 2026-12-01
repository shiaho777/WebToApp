package w;

import android.app.*;
import android.content.*;
import android.content.pm.ResolveInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.util.Base64;
import android.widget.Toast;
import org.json.*;
import java.io.*;
import java.math.BigInteger;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.interfaces.ECPublicKey;
import java.security.spec.*;
import java.util.Arrays;
import java.util.List;
import javax.crypto.*;
import javax.crypto.spec.*;

public final class Managed {
    static final int LINK = 7610;
    static final String D = "org.unifiedpush.android.distributor.";
    static final String C = "org.unifiedpush.android.connector.";
    static SharedPreferences prefs(Context c) { return c.getSharedPreferences("wta_cloud", Context.MODE_PRIVATE); }
    static String b64(byte[] b) { return Base64.encodeToString(b, Base64.NO_WRAP | Base64.URL_SAFE | Base64.NO_PADDING); }
    static byte[] dec(String s) { return Base64.decode(s, Base64.URL_SAFE); }

    static synchronized String secret(Context c, String key) {
        String value = prefs(c).getString(key, "");
        if (!value.isEmpty()) return value;
        byte[] bytes = new byte[32];
        new SecureRandom().nextBytes(bytes);
        StringBuilder hex = new StringBuilder();
        for (byte b : bytes) hex.append(String.format(java.util.Locale.ROOT, "%02x", b));
        value = hex.toString();
        prefs(c).edit().putString(key,value).commit();
        return value;
    }

    static String entry(Activity a, String url, boolean panel) {
        Uri u = Uri.parse(url);
        if (!"https".equals(u.getScheme()) || u.getPathSegments().size()!=3) return url;
        String api = u.buildUpon().path("/api/apps/"+u.getPathSegments().get(1)+"/runtime/").clearQuery().build().toString();
        prefs(a).edit().putString("api",api).putString("entry",url).apply();
        if (panel || !prefs(a).getBoolean("introduced",false)) {
            prefs(a).edit().putBoolean("introduced",true).apply();
            url += "&panel=1";
        }
        return url+"#installation="+secret(a,"installation");
    }

    static JSONObject request(Context c, String path, JSONObject data) throws Exception {
        String api=prefs(c).getString("api","");
        if (!api.startsWith("https://")) throw new IOException("No runtime");
        HttpURLConnection h=(HttpURLConnection)new URL(api+path).openConnection();
        try {
            h.setConnectTimeout(3500); h.setReadTimeout(4000); h.setInstanceFollowRedirects(false);
            h.setRequestMethod("POST"); h.setDoOutput(true);
            h.setRequestProperty("Content-Type","application/json");
            h.setRequestProperty("Authorization","Bearer "+secret(c,"installation"));
            try (OutputStream out=h.getOutputStream()) {out.write(data.toString().getBytes(StandardCharsets.UTF_8));}
            if (h.getResponseCode()/100!=2) throw new IOException("HTTP "+h.getResponseCode());
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try (InputStream in=h.getInputStream()) {
                byte[] buf=new byte[2048]; int n;
                while((n=in.read(buf))!=-1 && out.size()<65536) out.write(buf,0,n);
            }
            return new JSONObject(out.toString("UTF-8"));
        } finally { h.disconnect(); }
    }

    static void link(Activity a) {
        if (Build.VERSION.SDK_INT>=33 && a.checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0) {
            a.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},LINK);
            return;
        }
        Intent link = new Intent(Intent.ACTION_VIEW, Uri.parse("unifiedpush://link"));
        PackageManager manager = a.getPackageManager();
        List<ResolveInfo> providers = manager.queryIntentActivities(link, PackageManager.MATCH_DEFAULT_ONLY);
        if (providers.isEmpty()) {
            Toast.makeText(a,"UnifiedPush distributor required · 请先安装 UnifiedPush 分发器",Toast.LENGTH_LONG).show();
            return;
        }
        ResolveInfo preferred = manager.resolveActivity(link, PackageManager.MATCH_DEFAULT_ONLY);
        for (ResolveInfo provider : providers) {
            if (providers.size() == 1 || (preferred != null && provider.activityInfo.packageName.equals(preferred.activityInfo.packageName))) {
                select(a, provider);
                return;
            }
        }
        String[] names = new String[providers.size()];
        for (int i = 0; i < names.length; i++) names[i] = providers.get(i).loadLabel(manager).toString();
        new AlertDialog.Builder(a).setTitle("UnifiedPush").setItems(names, new DialogInterface.OnClickListener() {
            public void onClick(DialogInterface dialog, int index) { select(a, providers.get(index)); }
        }).show();
    }

    static void select(Activity a, ResolveInfo provider) {
        String pkg = provider.activityInfo.packageName;
        Intent link = new Intent(Intent.ACTION_VIEW, Uri.parse("unifiedpush://link"))
            .setClassName(pkg, provider.activityInfo.name);
        prefs(a).edit().putString("linking", pkg).apply();
        try { a.startActivityForResult(link, LINK); }
        catch (ActivityNotFoundException e) { prefs(a).edit().remove("linking").apply(); }
    }

    static void broadcast(Context c,String action,String id) {
        String distributor=prefs(c).getString("distributor","");
        if (distributor.isEmpty()) return;
        Intent i=new Intent(D+action).setPackage(distributor).putExtra("token",secret(c,"connection"));
        if(id!=null)i.putExtra("id",id);
        if (Build.VERSION.SDK_INT>=34) {
            BroadcastOptions options=BroadcastOptions.makeBasic();
            options.setShareIdentityEnabled(true);
            c.sendBroadcast(i,null,options.toBundle());
        } else {
            Intent dummy=new Intent().setPackage("org.unifiedpush.dummy_app");
            i.putExtra("pi",PendingIntent.getBroadcast(c,0,dummy,PendingIntent.FLAG_IMMUTABLE));
            c.sendBroadcast(i);
        }
    }

    static void result(Activity a,int result,Intent data) {
        String selected = prefs(a).getString("linking", "");
        prefs(a).edit().remove("linking").apply();
        if(result!=Activity.RESULT_OK || data==null || selected.isEmpty())return;
        PendingIntent pi=data.getParcelableExtra("pi");
        if(pi==null)return;
        String creator = pi.getCreatorPackage();
        if(creator!=null && !creator.equals(selected))return;
        prefs(a).edit().putString("distributor",selected).apply();
        broadcast(a,"REGISTER",null);
    }

    static void disable(Context c) {
        broadcast(c,"UNREGISTER",null);
        prefs(c).edit().remove("connection").remove("distributor").apply();
        new Thread(new Runnable() { public void run() {try{request(c,"subscription",new JSONObject().put("enabled",false));}catch(Exception ignored){}}}).start();
    }

    static byte[] fixed(BigInteger n){
        byte[] raw=n.toByteArray(),out=new byte[32];int length=Math.min(raw.length,32);
        System.arraycopy(raw,raw.length-length,out,32-length,length);return out;
    }
    static byte[] join(byte[]... chunks){
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        for(byte[] chunk:chunks)out.write(chunk,0,chunk.length);
        return out.toByteArray();
    }

    static synchronized JSONObject keys(Context c) throws Exception {
        SharedPreferences p=prefs(c);
        if(!p.contains("private")){
            KeyPairGenerator gen=KeyPairGenerator.getInstance("EC");
            gen.initialize(new ECGenParameterSpec("secp256r1"));
            KeyPair pair=gen.generateKeyPair();
            java.security.spec.ECPoint point=((ECPublicKey)pair.getPublic()).getW();
            byte[] auth=new byte[16];new SecureRandom().nextBytes(auth);
            p.edit().putString("private",b64(pair.getPrivate().getEncoded()))
                    .putString("public",b64(join(new byte[]{4},fixed(point.getAffineX()),fixed(point.getAffineY()))))
                    .putString("auth",b64(auth)).commit();
        }
        return new JSONObject().put("p256dh",p.getString("public","")).put("auth",p.getString("auth",""));
    }

    static byte[] mac(byte[] key, byte[] msg) throws Exception {
        Mac m=Mac.getInstance("HmacSHA256");m.init(new SecretKeySpec(key,"HmacSHA256"));return m.doFinal(msg);
    }
    static byte[] expand(byte[] key,String label,byte[] context) throws Exception{
        return mac(key,join(label.getBytes(StandardCharsets.US_ASCII),new byte[]{0},context,new byte[]{1}));
    }
    static boolean wake(Context c,byte[] raw) throws Exception{
        if(raw==null || raw.length<103 || raw.length>4096 || raw[20]!=65 || raw[21]!=4)return false;
        byte[] pub=Arrays.copyOfRange(raw,21,86);
        AlgorithmParameters params=AlgorithmParameters.getInstance("EC");
        params.init(new ECGenParameterSpec("secp256r1"));
        java.security.spec.ECPoint point=new java.security.spec.ECPoint(new BigInteger(1,Arrays.copyOfRange(pub,1,33)), new BigInteger(1,Arrays.copyOfRange(pub,33,65)));
        KeyFactory f=KeyFactory.getInstance("EC");
        java.security.PublicKey peer=f.generatePublic(new ECPublicKeySpec(point,params.getParameterSpec(ECParameterSpec.class)));
        SharedPreferences p=prefs(c);
        KeyAgreement dh=KeyAgreement.getInstance("ECDH");
        dh.init(f.generatePrivate(new PKCS8EncodedKeySpec(dec(p.getString("private","")))));dh.doPhase(peer,true);
        byte[] ikm=expand(mac(dec(p.getString("auth","")),dh.generateSecret()),"WebPush: info",join(dec(p.getString("public","")),pub));
        byte[] key=mac(Arrays.copyOf(raw,16),ikm);
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,new SecretKeySpec(Arrays.copyOf(expand(key,"Content-Encoding: aes128gcm",new byte[0]),16),"AES"),
            new GCMParameterSpec(128,Arrays.copyOf(expand(key,"Content-Encoding: nonce",new byte[0]),12)));
        byte[] payload=cipher.doFinal(raw,86,raw.length-86);
        return Arrays.equals(payload,new byte[]{115,121,110,99,2});
    }

    static void deliver(Context c) throws Exception {
        JSONArray messages=request(c,"pending",new JSONObject()).getJSONArray("messages");
        NotificationManager mgr=(NotificationManager)c.getSystemService(Context.NOTIFICATION_SERVICE);
        if(Build.VERSION.SDK_INT>=24 && !mgr.areNotificationsEnabled())return;
        for(int n=0;n<messages.length();n++){
            JSONObject m=messages.getJSONObject(n);int id=m.getInt("id");
            Intent open = new Intent(c, M.class).setAction("w.OPEN_NOTICE")
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra("cloud_notice", id);
            PendingIntent click=PendingIntent.getActivity(c,id,open,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
            Notification.Builder b;
            if(Build.VERSION.SDK_INT>=26){
                mgr.createNotificationChannel(new NotificationChannel("updates","Updates · 应用通知",NotificationManager.IMPORTANCE_DEFAULT));
                b=new Notification.Builder(c,"updates");
            }else b=new Notification.Builder(c);
            mgr.notify(id,b.setSmallIcon(c.getApplicationInfo().icon).setContentTitle(m.getString("title"))
                .setContentText(m.getString("body")).setContentIntent(click).setAutoCancel(true).build());
            request(c,"receipt",new JSONObject().put("notice",id).put("state","displayed"));
        }
    }

    public static class Receiver extends BroadcastReceiver {
        @Override public void onReceive(Context c,Intent i){
            String token=prefs(c).getString("connection","");
            if(token.isEmpty() || !token.equals(i.getStringExtra("token")))return;
            String action=i.getAction();
            PendingResult pending=goAsync();
            new Thread(new Runnable() { public void run() {
                try{
                    if((C+"NEW_ENDPOINT").equals(action)){
                        request(c,"subscription",keys(c).put("enabled",true).put("endpoint",i.getStringExtra("endpoint")));
                    }else if((C+"MESSAGE").equals(action)){
                        if(wake(c,i.getByteArrayExtra("bytesMessage")))deliver(c);
                    }else if((C+"UNREGISTERED").equals(action) || (C+"REGISTRATION_FAILED").equals(action)){
                        prefs(c).edit().remove("distributor").remove("connection").apply();
                        request(c,"subscription",new JSONObject().put("enabled",false));
                    }
                    String id=i.getStringExtra("id");if(id!=null)broadcast(c,"MESSAGE_ACK",id);
                }catch(Exception e){android.util.Log.w("WebToApp","Push synchronization failed");}
                finally{pending.finish();}
            }}).start();
        }
    }
    public static class WakeService extends android.app.Service {
        public android.os.IBinder onBind(Intent intent){return new android.os.Binder();}
    }
}
