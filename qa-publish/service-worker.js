const CACHE='household-asset-manager-v0.2.99-candidate.1';
const RECEIPT_DIR=new URL('./receipt-ocr/',self.registration.scope).pathname;
const RECEIPT_ASSETS=new URL('./receipt-ocr/assets/',self.registration.scope).pathname;
const FILES=[
  './pet-snack.css?v=0291',
  './pet-storybook.css?v=0292',
  './pet-dance.css?v=0293',
  './pet-hide.css?v=0296',
  './pet-blanket.css?v=0297c3',
  './pet-meal.css?v=0298',
  './pet-bond30.css?v=0290','./assets/bond30/baby-animal.svg?v=0290','./assets/bond30/baby-dino-r3-strip.webp?v=0290','./assets/bond30/baby-fairy-sleep.svg?v=0290','./assets/bond30/baby-fairy.svg?v=0290','./assets/bond30/baby-fantasy.svg?v=0290','./assets/bond30/baby-yokai.svg?v=0290','./assets/bond30/teen/animal-back.png?v=0290','./assets/bond30/teen/animal-front.png?v=0290','./assets/bond30/teen/animal-left.png?v=0290','./assets/bond30/teen/animal-right.png?v=0290','./assets/bond30/teen/animal-sleep.png?v=0290','./assets/bond30/teen/dino-back.png?v=0290','./assets/bond30/teen/dino-front.png?v=0290','./assets/bond30/teen/dino-left.png?v=0290','./assets/bond30/teen/dino-right.png?v=0290','./assets/bond30/teen/fairy-back.png?v=0290','./assets/bond30/teen/fairy-front.png?v=0290','./assets/bond30/teen/fairy-left.png?v=0290','./assets/bond30/teen/fairy-right.png?v=0290','./assets/bond30/teen/fairy-sleep.png?v=0290','./assets/bond30/teen/fantasy-back.png?v=0290','./assets/bond30/teen/fantasy-front.png?v=0290','./assets/bond30/teen/fantasy-left.png?v=0290','./assets/bond30/teen/fantasy-right.png?v=0290','./assets/bond30/teen/yokai-back.png?v=0290','./assets/bond30/teen/yokai-front.png?v=0290','./assets/bond30/teen/yokai-left.png?v=0290','./assets/bond30/teen/yokai-right.png?v=0290',
  './pet-care-r12.css?v=0288',
  './assets/pet-care-r12/animal-hungry.png?v=0288',
  './assets/pet-care-r12/dino-absence.webp?v=0288',
  './assets/pet-care-r12/dino-hungry.webp?v=0288',
  './assets/pet-care-r12/fairy-hungry.webp?v=0288',
  './assets/pet-care-r12/fantasy-absence.webp?v=0288',
  './assets/pet-care-r12/fantasy-hungry.webp?v=0288',
  './assets/pet-care-r12/yokai-absence.webp?v=0288',
  './assets/pet-care-r12/yokai-hungry.webp?v=0288',
  './transfer-model.js?v=0286',
  './transfer-store-r2.js?v=0286',
  './transfer-ui.js?v=0294',
  './transfer.css?v=0282',

  './external-reference-model.js?v=0280',
  './registered-reference-model.js?v=0280',
  './spending-reference-view.js?v=0280',
  './dcard-pending-model.js?v=0280',
  './dcard-pending-store.js?v=0280',
  './dcard-pending-view.js?v=0280',
  './dcard-pending-ui.js?v=0280',

  './yari-model.js?v=0280',
  './yari-store.js?v=0280',
  './yari-card.js?v=0282',
  './pet-adult-four.css?v=0280',
  './adult-four-art-data.js?v=0280',
  './pet-adult-four-core.js?v=0280',
  './pet-adult-four.js?v=0280',
  './assets/hq-adult-four/041924fdd1e4ed931d75d9f03fa0ef614e3b711b20ceb14a14e84508ffc0db7c.webp?v=0280',
  './assets/hq-adult-four/093c6d903aec074833d6507b8b656eb6d6dbdde121a3ed9b9d4defa9e63b28b7.webp?v=0280',
  './assets/hq-adult-four/09463d9ea0e15af71a93680e3bdaf0b383e6f90e5b5efeab641e7f8b90ca5832.webp?v=0280',
  './assets/hq-adult-four/0f78dd23b521e76aa5b625c2365ccc5a9862d55d3998a1a8dfcad4de4e800a0d.webp?v=0280',
  './assets/hq-adult-four/1018d26120325684fdba7afdb2254a4c86080be08e3309c25f8f8891e8c62493.webp?v=0280',
  './assets/hq-adult-four/10aa07e8166ba59aaf79b4bcd6e3f33f74e6bd1ea36e5732fb8d6a359f635e79.webp?v=0280',
  './assets/hq-adult-four/1250a0c683ed4eab6e8948c699cab4595ca0a049de156a21509b8db244622314.webp?v=0280',
  './assets/hq-adult-four/14ee237842cb333c4163cea901a186cffd2284ab17f32496fbdb5e286b5ba761.png?v=0280',
  './assets/hq-adult-four/16605ef237df60d40ef4d7d811f054db3b258cd3ab5cdefe9cdd64d849a563af.webp?v=0280',
  './assets/hq-adult-four/172f39d8e00571fbe0afe681e91c70e24dd9a65ae8107265bf8f2adadcfbc493.webp?v=0280',
  './assets/hq-adult-four/173828b70a871fb62a0d3a0cd0f6e912ca8ac855db715c9d70945cb240050e96.webp?v=0280',
  './assets/hq-adult-four/1b7c9e8d86e7d8c63591ccd1606cf37d6b91e61b649c634e0c691c5977eeae9f.webp?v=0280',
  './assets/hq-adult-four/1bf1ae95b5b605bfea5594f46f65579df3aa993e3fea0f58f700c1363c872953.webp?v=0280',
  './assets/hq-adult-four/1cc2b8a4a8bb274213432a091c09f5f5b96d8d71182f569d822462ff64559920.webp?v=0280',
  './assets/hq-adult-four/1eb0bd634c9adf90c5089d1b9cccfec724035eb80601951e399b8f37371eecab.webp?v=0280',
  './assets/hq-adult-four/20bd2816c93f61fa0f780f0fbcb0068c293b7329a62afb5328fa1377440a1c3b.svg?v=0280',
  './assets/hq-adult-four/2155416090792783e9dc77f0311760044712db36bc50eeb1b21c525cbe92faf4.webp?v=0280',
  './assets/hq-adult-four/22362b24cfaa4421790540164d162b6a913cf14178fca984e9cef8da2bde00af.webp?v=0280',
  './assets/hq-adult-four/23ee339964e45e6ab7feef108f68683cefcf1223c60592c8a6a8a0440d5b2589.webp?v=0280',
  './assets/hq-adult-four/26bb44d2e08ad6624574c769e91b4a2700a974358e0f0dfe9fd18b8a9c37fad3.webp?v=0280',
  './assets/hq-adult-four/26e387f577908db47dfe0a9780e44f29b3e5638455492954ef995e061c5a9f36.webp?v=0280',
  './assets/hq-adult-four/2760b0637f92ff9ab8449ff2f811b277aa76d8d92a27d50a3bb159fc31cff4aa.webp?v=0280',
  './assets/hq-adult-four/2a1a7a3e3aa4e6f29ceae5a8eaa21e617d98ceea04fc050a9319512c6a494ddf.webp?v=0280',
  './assets/hq-adult-four/2b486736a25e1a365a8d14a65cede99351a5e636c04be76897751fa0a6c90a47.webp?v=0280',
  './assets/hq-adult-four/2d360146e2afcb4a9beb93992cff3f3c89a3a8f4920ee961721dd8a9b6d9fc0d.webp?v=0280',
  './assets/hq-adult-four/2e325c959172441372a79a982421e2580a45bf37a1c11452928e80e71fd3dc43.webp?v=0280',
  './assets/hq-adult-four/2fc6f347e06ccb7bbfcb8013943055aea7b10b6d178a2185d1e7f814404a6985.png?v=0280',
  './assets/hq-adult-four/32f52843c476e75cd7420379f3cb3e813d13c0b4cb685bc18fa30516abf72d28.webp?v=0280',
  './assets/hq-adult-four/39fa3f2234c260c871b33b1fe2790ec2107bb96074b3557abdd330e5d870a2dd.svg?v=0280',
  './assets/hq-adult-four/3d7479f66532581ccb2c6e087825611c48dc818cbdb7080fa2d0a28e2f3d3c70.webp?v=0280',
  './assets/hq-adult-four/3db4e6b719259a42d1843d198f3a702ce719f86579678b08663ea56a04faa965.webp?v=0280',
  './assets/hq-adult-four/3e29fb2ee1cf146ef91afdf905050b71ff40559fb23e58568f62bcdfdb163738.webp?v=0280',
  './assets/hq-adult-four/40a2ebd29aaefa34cb06d59b0057a9c122b2990f4e339bdcde8f73d4411c2953.webp?v=0280',
  './assets/hq-adult-four/413c687ac46a956a216733959aa6642b456cbe5782c9d764b0333c70ebf3b60b.webp?v=0280',
  './assets/hq-adult-four/4195b5e3cfe9a19d9c6d98932c33f657df085a573721dd2bc4394b66954cad4f.webp?v=0280',
  './assets/hq-adult-four/42438fe99135876627bcb551efa15db0952f3cf3bd80ec0a5819ba479d6be364.webp?v=0280',
  './assets/hq-adult-four/48122e10a8e2f605127c4d0a0c08ddb3be9fe831a4d7a0ba4372305e571ad03e.webp?v=0280',
  './assets/hq-adult-four/486442c254947f91c9474dfc94cfa4f2b25b69f6a064b3601615076e222a55fc.webp?v=0280',
  './assets/hq-adult-four/4c65038ccb2e625fd437eb081d63ab72a17b0ce90401744a51e2920cfa3bd4ae.webp?v=0280',
  './assets/hq-adult-four/5034aceb409ef272942451050d7c4e8b3251f5338976eac1123aac35a18d2a29.svg?v=0280',
  './assets/hq-adult-four/5080fb1eaaf1b4a20cc953f1bf8fef71a4df39f879fd7389656e834a720e213d.webp?v=0280',
  './assets/hq-adult-four/532d898f8e5b702b4a99a3cd345b9e7dc00ee3ed389361ed050faf4df1293e32.svg?v=0280',
  './assets/hq-adult-four/551d29c28b7c58ee4c6831a13b6935baff241e90f92725ef2ed8ad4f58d47c6b.webp?v=0280',
  './assets/hq-adult-four/570c6054e7a8faf4f78181f4b48a88f6c965e1e849f23f2ef17a947f8931c95a.webp?v=0280',
  './assets/hq-adult-four/582138183469677e5cd0ce72a7218aefe23fdfb2bc1c20a14166a54cefd7023a.webp?v=0280',
  './assets/hq-adult-four/5e061d60cae4838324641df15a066832349fc027ca565e68e0ce29d4986a4e76.webp?v=0280',
  './assets/hq-adult-four/5f47cfc1140fc89df44f9933d965daae80eb67a14cea67523f17b28da4732b1d.webp?v=0280',
  './assets/hq-adult-four/5f7b24e2191de00d366cef048e6ce2bb33d4e1846bf2fe1a1b99027c309522a6.webp?v=0280',
  './assets/hq-adult-four/6032b1a5966103d23a1ab18686f1f4a9eb8c2e09c2098240adc3199f788f642f.webp?v=0280',
  './assets/hq-adult-four/63ea9b423ec39a43c099926a5e944f439b7d9ac12a23242d6c17727a40312fcb.svg?v=0280',
  './assets/hq-adult-four/645fe90b6cc499da815b6adc32f492030012fce220d0a05a4c141e85e94cd2df.webp?v=0280',
  './assets/hq-adult-four/660ae1956e76ffad77521f773a9e8f9629dc961d27392e6917108fa5e2de8b9b.webp?v=0280',
  './assets/hq-adult-four/678fd03409c35e68d6ab601cf82ccaff69cc594c6a88322a28790737e53291dc.webp?v=0280',
  './assets/hq-adult-four/68a361dc2a39a430c154ea1af341af8ef03366e5a7a8cc65cc5b9328ce7677fa.webp?v=0280',
  './assets/hq-adult-four/69f75601c389a46a64d89b3ff336b81dfd0b866ed8f57be8ac5c3db0902fc10f.webp?v=0280',
  './assets/hq-adult-four/6b459a68e5d53a7160bb9338d1b9ff96e3593f173647adf0e4d1db4fcf7102c5.webp?v=0280',
  './assets/hq-adult-four/72ae643a5ba07b2d051ea0687526ce5316bdd4ef9e607a563df00560dc81a4a5.svg?v=0280',
  './assets/hq-adult-four/72d2257f43595048807a99570825f829df0aafbf36c80e0afa8b5ee7de492bff.webp?v=0280',
  './assets/hq-adult-four/730c0fa59acf6afc1c46070087bad51ce4e39f338b26538aee49fdf2c9815e0a.webp?v=0280',
  './assets/hq-adult-four/79146b918340dba0a3e57a3c8c4f78b9ab5b9462b7954b7716a70c4044c1873a.webp?v=0280',
  './assets/hq-adult-four/7c17d2de2dc06d0ad3b7454f56acd7b8582e4a3b6be3a3f29ca40fa26a8f7712.webp?v=0280',
  './assets/hq-adult-four/7c7173f9cfe76aadc5c77b486ce4cfda68ff0d561ad1565f6e2f400a1fd1f146.webp?v=0280',
  './assets/hq-adult-four/7df59129669e1f5a09b1dde9674792ff2b11e6bc6e491fd80f7bae1f0e0b79ef.webp?v=0280',
  './assets/hq-adult-four/7f9b3cbb51796ac7988ff47b829e89bb20b5dfde84a04619b28c1428f9eefe3d.webp?v=0280',
  './assets/hq-adult-four/8082bc595a6934dfc6654d84eacb045e204709fdc87fdf68702bb80371c44b60.webp?v=0280',
  './assets/hq-adult-four/80e770f2b31679c59e56e28cc62611f9d2664ab5ad8234866f6eaa336ac61f27.webp?v=0280',
  './assets/hq-adult-four/838dab4b743cf042dde1ac82d06ec30f0fe7dd8358e99a762761b42f0ca97373.webp?v=0280',
  './assets/hq-adult-four/847c2f2c29b9d8c6f93d15909c6136399fc77b62be4f0a08afd754831a4f9a0d.webp?v=0280',
  './assets/hq-adult-four/85e93b746dbd818d06da5b3ce1b2c182db3c3ca8583a48d1f76ad323c926660e.webp?v=0280',
  './assets/hq-adult-four/889021a702edfbb30d1f456e4ce1735fa40f1743d162cc9aea54fb24a3e334f0.webp?v=0280',
  './assets/hq-adult-four/892d210532e9823fe3e8b4af6cb0948d0ba3a2f9ffedf0f13ee535ced7e1a73c.webp?v=0280',
  './assets/hq-adult-four/8b39d9c8fa1880a42e63e9047876aa827904c811ae851561af0318555a71b488.webp?v=0280',
  './assets/hq-adult-four/90262f644bd0cb79269f86b0472a2a8fd3b60aac89546f10918a8bebb70c2e9b.webp?v=0280',
  './assets/hq-adult-four/9420edce3c27d871ada4492aa966ff3fe213f36a33cdc5fba592ec0486eceabf.webp?v=0280',
  './assets/hq-adult-four/94877b20fb24d4298c798f2b9da2d52f17d6b8f5b6104abd13f4ee7e8eaaec93.webp?v=0280',
  './assets/hq-adult-four/963fc24671fe082375c77f8e5ddffc5ba70f40789c53a7119b6a93ce53891e29.webp?v=0280',
  './assets/hq-adult-four/972e09efa9ffb9fe20a2b9496be57f3d70fa576fc9da11869d84d518a7322a12.webp?v=0280',
  './assets/hq-adult-four/992220929828595b88db9895a61ab0cc8872388371c1c737923c55ec2b7128f1.webp?v=0280',
  './assets/hq-adult-four/9a198951395fca9628b3b2dfed9fd0dbf08994b848be338014c79fa3008d571d.webp?v=0280',
  './assets/hq-adult-four/9aec5ab9ea8447da0ea6229a63dd899c8da1328a71430af7409575e495240e22.webp?v=0280',
  './assets/hq-adult-four/a10dee4940878138c2baaef62908856e15b80ef04c41baa0a75493f7c7cd4f42.svg?v=0280',
  './assets/hq-adult-four/a395a60d1c39fe2ea05519f17b46b8de8266e26a5456494dbbceaadcf0f33b34.webp?v=0280',
  './assets/hq-adult-four/a471054596da264f7b3c35139d286ea86141646fedec9da78fa660cffc2ab1e1.webp?v=0280',
  './assets/hq-adult-four/aaa6c5f32ff3bbf9f7bf3874c880696f00cb7ef41e15fa8ce8f571e3ff371e7e.webp?v=0280',
  './assets/hq-adult-four/aab5b0cd7173aea3ce4e7705cf2554bf511c3921d28dd37d5cc8c5c6eff97096.webp?v=0280',
  './assets/hq-adult-four/b29f830428de5383ae8ebda3546415556cf4fd8793f90a835fe5ce4dc0dfcd8e.webp?v=0280',
  './assets/hq-adult-four/b4116cccee8c807fca84796801a2fa5e30d1e0ad4005c3a9e21f2a90e9d16ade.webp?v=0280',
  './assets/hq-adult-four/b497316bc5298bd2e4a3c3d99933581707794b536b25ea4477d4a01586d05bfa.webp?v=0280',
  './assets/hq-adult-four/b8118b0b2287394e1fb6c7efea96383a5eeaa85af4ee2015226f6bac505fb30d.webp?v=0280',
  './assets/hq-adult-four/ba76d776329dd4e2cb135fc2b971db328aa9975d8705f5dc12c1967d88e668f9.webp?v=0280',
  './assets/hq-adult-four/c64419a5111ff940ee14a66bae17e7a0d44729c0cca5a1a6e68635f2d6a14916.webp?v=0280',
  './assets/hq-adult-four/c9191fe3a24ec39f4e54e500a29440b2f3c4d0ae58162fea10df491e458c32b8.webp?v=0280',
  './assets/hq-adult-four/cc4c9af44359cba44f387888a5a7f12ec069d6a0c9a59d16dbc82f6b0243eb93.webp?v=0280',
  './assets/hq-adult-four/cd3321b75e54cad011810713252f67c5b93c5d8dc869d5b4b0614b37baccb918.webp?v=0280',
  './assets/hq-adult-four/cd7896147e37bb5ec733dc8e6facd981ad0f450c1904944e0f9f0321b045d9cc.webp?v=0280',
  './assets/hq-adult-four/ce009e38eb9fa917f49b5e4a322b594912dce62b7cb6915e94d5a7b2bb853877.webp?v=0280',
  './assets/hq-adult-four/cf70806806eb3912c2f008d95261709733267e9e4769f67634c65af352fca44a.webp?v=0280',
  './assets/hq-adult-four/d2cd8ab04e7f695c932b4f79d012c85f90772b9a2f9eeea08c143cc329bf1d3b.webp?v=0280',
  './assets/hq-adult-four/d2ecd8219b9a44ea48cb6a84f1e06be2e51a302b9dc3799b96e89d965cd96655.webp?v=0280',
  './assets/hq-adult-four/d3317b2501ba3497b5ca359f1c1ba3a17448144b2665c82f4a8a962cf6512b21.webp?v=0280',
  './assets/hq-adult-four/d3e3976cd9a7f20990d311fdf263a564ccdfe28928407dfacea423484c1835d5.webp?v=0280',
  './assets/hq-adult-four/d42fd87a3422d1589b51599e2d5836f0c1396328eb94f823762192f9c45a6405.webp?v=0280',
  './assets/hq-adult-four/dc8e858b36532855c9217df5014e72e348bc2e8e13aa394bc9ff76c2d5934d73.webp?v=0280',
  './assets/hq-adult-four/dd3133b926a5cd8e7b4a7f09e1b6fa352ec8df51404f5291859910cdb6782c4e.webp?v=0280',
  './assets/hq-adult-four/dd520114b4c49833d8033d2780d0cc56daabb19f351fa05ddc049a79df51ebbe.webp?v=0280',
  './assets/hq-adult-four/df77d20e77db64664d3e68572f7ee33ea468ba2a86396fa2f2c1c535f2835049.webp?v=0280',
  './assets/hq-adult-four/e33297d593c18b1bca0f3cc504e995f2f3922cb0415ba2a93f27f38b15f6384d.svg?v=0280',
  './assets/hq-adult-four/e496063aa496219a130510ec41f8e73d9c0695ef68bbceefa40ec91d0756647a.webp?v=0280',
  './assets/hq-adult-four/e67e611fde86e18fcc0187cc5eaf4a9acc19ab2607d7718a59cc93b8c109a7a9.webp?v=0280',
  './assets/hq-adult-four/e7dd12c43aaa30aea5f5297e66afb86660a0bcd6511e0cd30d53bd6dae2e4ba5.webp?v=0280',
  './assets/hq-adult-four/e90ea42e614c0d9e5642cad13d0b7a3bd51e1302782c407a9505cc4020984f7d.webp?v=0280',
  './assets/hq-adult-four/ea3846be37e81113df2751110d6f233a302dab629c465e3897c702c700cbc346.webp?v=0280',
  './assets/hq-adult-four/eda3fc27c7d9c2e070210d75b47d6b071127515fd3b304b7bf07d18f5f9c5586.webp?v=0280',
  './assets/hq-adult-four/ef1d2aa9db8849f793c694d400e1e839f1e36005db46db8370017dd85a826428.webp?v=0280',
  './assets/hq-adult-four/f0dbef9cf0e8a94fdaded1bfe7ec0a9c3378262241dd8e985cdd50ace6844494.webp?v=0280',
  './assets/hq-adult-four/f10dbd874491732ec5b62a61adb61755fbb97d74df7a4d04fdab4dd5086d827d.webp?v=0280',
  './assets/hq-adult-four/f28af876c002461b0564699267e540174901d000d722963b0b6d6c4041add972.webp?v=0280',
  './assets/hq-adult-four/f500c732b6cdeb2b965230d6b7e5f739759061feac1a6d57043dd66758f5f810.webp?v=0280',
  './assets/hq-adult-four/f83691a969dcaa11d4712e3d4725fde2ed6d28b7d45f8e755d93004ee1db09d6.webp?v=0280',
  './assets/hq-adult-four/f88ac1ad20b1cfcd5dc69f7b32aa91d2f23989791bc3c70a742cd4f3a45464c4.webp?v=0280',
  './assets/hq-adult-four/f8f38ba79f041105c1aeab24724dd763ef26134160bf3313b33499541a389501.svg?v=0280',
  './assets/hq-adult-four/fac2d02228d7e8fe4c6415811edfb2c99598869d305c336a723219da790176e9.webp?v=0280',
  './assets/hq-adult-four/fbaa57035bbfc8d95082ef88f49b9bf07a8a5098f66c0cedcc551a421c5626d5.webp?v=0280',
  './assets/hq-adult-four/fbbb732629830370c76a8b1519a2bb7fc3ed7f8413f66ad3003fd11993c24054.webp?v=0280',
  './pet-adult-animal.css?v=0280','./pet-adult-animal.js?v=0280','./adult-animal-art-data.js?v=0280','./assets/pet-care-brush-down.svg?v=0280','./assets/hq-adult-animal/blink.webp?v=0280','./assets/hq-adult-animal/brush.svg?v=0280','./assets/hq-adult-animal/ear-0.webp?v=0280','./assets/hq-adult-animal/ear-1.webp?v=0280','./assets/hq-adult-animal/ear-2.webp?v=0280','./assets/hq-adult-animal/ear-3.webp?v=0280','./assets/hq-adult-animal/food.svg?v=0280','./assets/hq-adult-animal/mouth.webp?v=0280','./assets/hq-adult-animal/sleep.webp?v=0280','./assets/hq-adult-animal/tail-1.webp?v=0280','./assets/hq-adult-animal/tail-2.webp?v=0280','./assets/hq-adult-animal/tail-3.webp?v=0280','./pet-teen.css?v=0280','./teen-art-data.js?v=0280','./pet-teen.js?v=0290','./assets/hq-teen/fantasy-front-motion.webp?v=0280','./assets/hq-teen/fantasy-front-face.webp?v=0280','./assets/hq-teen/fantasy-left-motion.webp?v=0280','./assets/hq-teen/fantasy-back-motion.webp?v=0280','./assets/hq-teen/fantasy-right-motion.webp?v=0280','./assets/hq-teen/fantasy-food.svg?v=0280','./assets/hq-teen/fantasy-closed.webp?v=0280','./assets/hq-teen/fantasy-chew.webp?v=0280','./assets/hq-teen/fairy-front-motion.webp?v=0280','./assets/hq-teen/fairy-front-face.webp?v=0280','./assets/hq-teen/fairy-left-motion.webp?v=0280','./assets/hq-teen/fairy-back-motion.webp?v=0280','./assets/hq-teen/fairy-right-motion.webp?v=0280','./assets/hq-teen/fairy-food.svg?v=0280','./assets/hq-teen/fairy-closed.webp?v=0280','./assets/hq-teen/fairy-chew.webp?v=0280','./assets/hq-teen/fairy-sleep.webp?v=0280','./assets/hq-teen/yokai-base.webp?v=0280','./assets/hq-teen/yokai-front-motion.webp?v=0280','./assets/hq-teen/yokai-front-face.webp?v=0280','./assets/hq-teen/yokai-left-motion.webp?v=0280','./assets/hq-teen/yokai-back-motion.webp?v=0280','./assets/hq-teen/yokai-right-motion.webp?v=0280','./assets/hq-teen/yokai-food.svg?v=0280','./assets/hq-teen/yokai-closed.webp?v=0280','./assets/hq-teen/yokai-chew.webp?v=0280','./assets/hq-teen/yokai-sleep-half.webp?v=0280','./assets/hq-teen/yokai-sleep-closed.webp?v=0280','./assets/hq-teen/dino-front-face.webp?v=0280','./assets/hq-teen/dino-left-motion.webp?v=0280','./assets/hq-teen/dino-back-motion.webp?v=0280','./assets/hq-teen/dino-right-motion.webp?v=0280','./assets/hq-teen/dino-food.svg?v=0280','./assets/hq-teen/dino-closed.webp?v=0280','./assets/hq-teen/dino-chew.webp?v=0280','./assets/hq-teen/animal-front-ears.webp?v=0280','./assets/hq-teen/animal-left-ears.webp?v=0280','./assets/hq-teen/animal-left-tail.webp?v=0280','./assets/hq-teen/animal-back-ears.webp?v=0280','./assets/hq-teen/animal-back-tail.webp?v=0280','./assets/hq-teen/animal-right-ears.webp?v=0280','./assets/hq-teen/animal-right-tail.webp?v=0280','./assets/hq-teen/animal-half.webp?v=0280','./assets/hq-teen/animal-closed.webp?v=0280','./assets/hq-teen/animal-mouthClosed.webp?v=0280','./assets/hq-teen/animal-mouthChew.webp?v=0280','./assets/hq-teen/animal-sleep.webp?v=0280','./assets/hq-teen/animal-food.svg?v=0280','./assets/pet-care-brush.svg?v=0280','./assets/pet-care-hairbrush.svg?v=0280','./assets/pet-care-sponge.svg?v=0280','./assets/pet-care-cloth.svg?v=0280','./pet-sleep.css?v=0280','./sleep-controller.js?v=0288','./assets/animal-drowsy-mouth.webp?v=0280','./assets/animal-sleep.webp?v=0280','./assets/dino-sleep-mouth.webp?v=0280','./assets/fairy-sleep-mouth.webp?v=0280','./assets/fairy-sleep.webp?v=0280','./assets/fantasy-sleep-mouth.webp?v=0280','./assets/yokai-sleep-face.webp?v=0280','./pet-ball.css?v=0280','./assets/pet-ball.svg','./pet-brush.css?v=0280','./assets/pet-care-brush.svg','./assets/pet-care-hairbrush.svg','./assets/pet-care-cloth.svg','./assets/pet-care-sponge.svg','./','./index.html','./styles.css?v=0299c1','./db.js?v=0299c1','./dcard-import.js?v=0280','./analysis.js?v=0286','./pet-game.css?v=0293','./pet-hq.css?v=0280','./pet-art.js?v=0280','./pet-illustration.js?v=0295','./assets/pet-unified-atlas.webp?v=0280','./assets/pet-room-animal.svg?v=0280','./assets/pet-room-fantasy.svg?v=0280','./assets/pet-room-fairy.svg?v=0280','./assets/pet-room-yokai.svg?v=0280','./assets/pet-room-dino.svg?v=0280','./assets/pet-baby-chew-closed-q95.webp?v=0280','./assets/pet-baby-food-types.svg?v=0280','./assets/pet-blink-fantasy-baby.webp?v=0280','./assets/pet-gaze-yokai-baby.svg?v=0280','./assets/pet-blink-animal-baby.webp?v=0280','./assets/pet-animal-baby-blink-ear.webp?v=0280','./assets/pet-baby-tail-sides.webp?v=0280','./assets/pet-fantasy-baby-wings.webp?v=0280','./assets/pet-fairy-baby-wings.webp?v=0280','./assets/pet-fairy-baby-wing-fold.webp?v=0280','./assets/pet-fairy-baby-wing-axis.webp?v=0280','./assets/pet-yokai-baby-tail.webp?v=0280',
  './assets/pet-yokai-baby-tail-swing.webp?v=0280',
  './assets/pet-yokai-baby-tail-swing-fixed.webp?v=0280','./assets/pet-blink-dino-baby.webp?v=0280','./assets/pet-blink-fairy-baby.webp?v=0280','./pet-game.js?v=0298c1','./app.js?v=0299c1','./manifest.webmanifest','./icon-192.png','./icon-512.png','./assets/hq-baby/animal-base.webp?v=0280','./assets/hq-baby/animal-face.webp?v=0280','./assets/hq-baby/animal-motion.webp?v=0280','./assets/hq-baby/animal-food.webp?v=0280','./assets/hq-baby/dino-base.webp?v=0280','./assets/hq-baby/dino-face.webp?v=0280','./assets/hq-baby/dino-motion.webp?v=0280','./assets/hq-baby/dino-food.webp?v=0280','./assets/hq-baby/fantasy-base.webp?v=0280','./assets/hq-baby/fantasy-face.webp?v=0280','./assets/hq-baby/fantasy-motion.webp?v=0280','./assets/hq-baby/fantasy-food.webp?v=0280','./assets/hq-baby/yokai-base.webp?v=0280','./assets/hq-baby/yokai-face.webp?v=0280','./assets/hq-baby/yokai-motion.webp?v=0280','./assets/hq-baby/yokai-food.webp?v=0280','./assets/hq-baby/fairy-base.webp?v=0280','./assets/hq-baby/fairy-face.webp?v=0280','./assets/hq-baby/fairy-motion.webp?v=0280','./assets/hq-baby/fairy-food.webp?v=0280','./assets/hq-growth/animal-teen.webp?v=0280','./assets/hq-growth/animal-adult.webp?v=0280','./assets/hq-growth/fantasy-teen.webp?v=0280','./assets/hq-growth/fantasy-adult.webp?v=0280','./assets/hq-growth/fairy-teen.webp?v=0280','./assets/hq-growth/fairy-adult.webp?v=0280','./assets/hq-growth/yokai-teen.webp?v=0280','./assets/hq-growth/yokai-adult.webp?v=0280','./assets/hq-growth/dino-teen.webp?v=0280','./assets/hq-growth/dino-adult.webp?v=0280','./pet-room.css?v=0280','./pet-room.js?v=0280','./pet-room-store.js?v=0280','./assets/habitats/animal.webp','./assets/habitats/dino.webp','./assets/habitats/dusk.webp','./assets/habitats/fairy.webp','./assets/habitats/fantasy.webp','./assets/habitats/lake.webp','./assets/habitats/stars.webp','./assets/habitats/yokai.webp'];

self.addEventListener('install',e=>{
  e.waitUntil(
    caches.open(CACHE)
      .then(c=>c.addAll(FILES.map(url=>new Request(url,{cache:'reload'}))))
      .then(()=>self.skipWaiting())
  );
});

self.addEventListener('activate',e=>{
  e.waitUntil(
    caches.keys()
      .then(keys=>Promise.all(keys.filter(k=>k.startsWith('household-asset-manager-')&&k!==CACHE).map(k=>caches.delete(k))))
      .then(()=>self.clients.claim())
  );
});

// Use only the current release cache. Never use an HTML fallback for a missing image or script.
const STATIC_URLS=new Set(FILES.filter(n=>/\.(?:js|css|webp|png|svg|jpg|jpeg|gif|woff2?)(?:\?|$)/i.test(n)).map(n=>new URL(n,self.registration.scope).href));
async function serve(request){
  const cache=await caches.open(CACHE);
  const isStatic=STATIC_URLS.has(request.url);
  if(isStatic){const hit=await cache.match(request);if(hit)return hit;}
  try{
    const response=await fetch(request,{cache:'no-cache'});
    if(response&&response.ok&&(isStatic||request.mode==='navigate')){
      try{await cache.put(request,response.clone());}catch(_){/* Quota failure must not discard a valid network response. */}
    }
    return response;
  }catch(error){
    const hit=await cache.match(request);if(hit)return hit;
    if(request.mode==='navigate'&&!new URL(request.url).pathname.startsWith(RECEIPT_DIR)){const page=await cache.match('./index.html');if(page)return page;}
    throw error;
  }
}
self.addEventListener('fetch',e=>{
  const url=new URL(e.request.url);
  // The receipt reader owns verification and optional persistence of its assets.
  if(e.request.method!=='GET'||url.origin!==self.location.origin||url.pathname.startsWith(RECEIPT_ASSETS))return;
  e.respondWith(serve(e.request));
});
