#include "fc_link.h"
#include <cstring>
#if defined(FCL_HOST)
#include <openssl/hmac.h>
#include <openssl/crypto.h>
#elif defined(ARDUINO)
#include <mbedtls/md.h>
extern "C" {
#include <mbedtls/constant_time.h>
}
#else
#error Select an approved crypto backend
#endif
namespace fcl {
bool hmac_tag(const Key& key,const Mac& sender,const Mac& receiver,const uint8_t* prefix,std::array<uint8_t,16>& out){
    uint8_t msg[102];std::memcpy(msg,"FC_LINK_V1",10);std::memcpy(msg+10,sender.data(),6);std::memcpy(msg+16,receiver.data(),6);std::memcpy(msg+22,prefix,80);uint8_t digest[32];
#if defined(FCL_HOST)
    unsigned n=0;if(!HMAC(EVP_sha256(),key.data(),int(key.size()),msg,sizeof(msg),digest,&n)||n!=32)return false;
#else
    const auto* md=mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);if(!md||mbedtls_md_hmac(md,key.data(),key.size(),msg,sizeof(msg),digest)!=0)return false;
#endif
    std::memcpy(out.data(),digest,16);return true;
}
bool tag_equal(const uint8_t* a,const uint8_t* b){
#if defined(FCL_HOST)
    return CRYPTO_memcmp(a,b,16)==0;
#else
    return mbedtls_ct_memcmp(a,b,16)==0;
#endif
}
}
